"""Main chatbot logic"""
import json
import nltk
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

class SimpleChatbot:
    def __init__(self, intents_file):
        self.intents = self.load_intents(intents_file)
        self.vectorizer = TfidfVectorizer()
        self.all_patterns = []
        self.pattern_to_intent = {}
        self._build_index()
    
    def load_intents(self, filepath):
        with open(filepath, 'r') as f:
            return json.load(f)
    
    def _build_index(self):
        for intent in self.intents.get('intents', []):
            for pattern in intent.get('patterns', []):
                self.all_patterns.append(pattern)
                self.pattern_to_intent[pattern] = {
                    'tag': intent['tag'],
                    'responses': intent.get('responses', [])
                }
    
    def get_response(self, user_input, session_id='default'):
        if not self.all_patterns:
            return {'response': "I haven't been trained yet.", 'intent': 'unknown', 'confidence': 0.0}
        
        try:
            all_texts = [user_input] + self.all_patterns
            tfidf = self.vectorizer.fit_transform(all_texts)
            similarities = cosine_similarity(tfidf[0:1], tfidf[1:])
            best_idx = similarities.argmax()
            confidence = float(similarities[0][best_idx])
            
            if confidence < 0.3:
                return {'response': "I'm not sure I understand. Could you rephrase?", 
                       'intent': 'unknown', 'confidence': confidence}
            
            matched = self.all_patterns[best_idx]
            intent_data = self.pattern_to_intent[matched]
            import random
            response = random.choice(intent_data['responses'])
            
            return {'response': response, 'intent': intent_data['tag'], 'confidence': confidence}
        except:
            return {'response': "Error processing request", 'intent': 'error', 'confidence': 0.0}
