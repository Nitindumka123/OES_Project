
import google.generativeai as genai
import json
from database import Config

genai.configure(api_key=Config.GEMINI_API_KEY)

class AIHandler:
    def __init__(self):
        self.model = genai.GenerativeModel(Config.GEMINI_MODEL)

    def generate_questions(self, topic, types, count=5):
        prompt = f"""
        Generate {count} questions for an online exam on the topic '{topic}'.
        The questions should be of the following types: {', '.join(types)}.
        Return the result ONLY as a JSON array of objects.
        Each object MUST have:
        - question_text (string)
        - question_type (string: EXACTLY 'MCQ', 'FIB', 'TF', or 'Descriptive')
        - options (array of strings, ONLY for MCQ, must have exactly 4 items)
        - correct_answer (string: for MCQ use the full text of the correct option, for TF use 'True' or 'False', for FIB use the missing word)
        - points (int: defaults to 1)
        
        Example format:
        [
          {{
            "question_text": "What is Python?",
            "question_type": "MCQ",
            "options": ["A programming language", "A snake", "A car", "A fruit"],
            "correct_answer": "A programming language",
            "points": 1
          }}
        ]
        """
        try:
            response = self.model.generate_content(prompt)
            # Remove markdown code blocks if present
            content = response.text.strip()
            if content.startswith('```json'):
                content = content[7:-3]
            elif content.startswith('```'):
                content = content[3:-3]
            return json.loads(content)
        except Exception as e:
            print(f"AI Error: {e}")
            return []

    def evaluate_descriptive(self, question, student_answer, correct_answer):
        prompt = f"""
        Evaluate the student's answer for a descriptive question.
        Question: {question}
        Correct Answer Concept: {correct_answer}
        Student's Answer: {student_answer}
        
        Provide:
        1. Score out of 100 (integer)
        2. Brief feedback (string)
        
        Return ONLY as JSON: {{"score": 85, "feedback": "Good explanation, but missed X point."}}
        """
        try:
            response = self.model.generate_content(prompt)
            content = response.text.strip()
            if content.startswith('```json'):
                content = content[7:-3]
            elif content.startswith('```'):
                content = content[3:-3]
            return json.loads(content)
        except Exception as e:
            print(f"AI Error: {e}")
            return {"score": 0, "feedback": "Error evaluating answer."}

    def generate_student_insights(self, performance_data):
        prompt = f"""
        Analyze the student's exam performance and provide insights.
        Performance Data: {json.dumps(performance_data)}
        
        Provide:
        1. Weak area (string)
        2. Improvement percentage compared to previous (if data available) (string)
        3. Recommended study topic (string)
        4. Overall performance summary (string)
        
        Return ONLY as JSON: 
        {{
          "weak_area": "Loops and Recursion",
          "improvement": "15%",
          "recommendation": "Practice more on time complexity",
          "summary": "You have a good grasp of basics but need work on optimization."
        }}
        """
        try:
            response = self.model.generate_content(prompt)
            content = response.text.strip()
            if content.startswith('```json'):
                content = content[7:-3]
            elif content.startswith('```'):
                content = content[3:-3]
            return json.loads(content)
        except Exception as e:
            print(f"AI Error: {e}")
            return None

ai_handler = AIHandler()
