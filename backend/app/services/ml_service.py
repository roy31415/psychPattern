import numpy as np 
import pandas as pd 
from sklearn.preprocessing import StandardScaler    #norms features to same scale 
from sklearn.cluster import KMeans  #unsupervised pattern grouping 
from sklearn.linear_model import LinearRegression   #Trend detention 
from scipy import stats     #Stats func 
from typing import Optional 
import re 


class SentimentAnalyzer: 
    NEGATIVE_MENTAL_HEALTH_WORDS = {
        "anxious", "anxiety", "panic", "depressed", "hopeless"
    } 

    POSITIVE_MENTAL_HEALTH_WORDS = {
        "happy", "grateful", "hopeful"
    } 

    CRISIS_INDICATORS = {
        "suicidal", "suicide"
    } 

    #analyze text and returns sentiment scores and crisis flags. 
    def analyze(self, text: str) -> dict: 
        if not text: 
            return {"sentiment_score": 0.0, "detected_tags": [], "crisis_flag": False} 
        
        text_lower = text.lower() 
        words = set(re.sub(r'[^\w\s]', '', text_lower).split()) 

        #count +ve and neg word matches 
        positive_matches = words & self.POSITIVE_MENTAL_HEALTH_WORDS 
        negative_matches = words & self.NEGATIVE_MENTAL_HEALTH_WORDS 

        #check for crisis indicators 
        crisis_flag = any(indicator in text_lower for indicator in self.CRISIS_INDICATORS) 

        
        total_words = len(words) if words else 1 
        pos_ratio = len(positive_matches) / total_words 
        neg_ratio = len(negative_matches) / total_words 

        #weighted difference: neg words count more in mental health context 
        sentiment_score = round(pos_ratio - (neg_ratio * 1.5), 3) 
        sentiment_score = max(-1.0, min(1.0, sentiment_score)) 

        #create detected tags from matched words 
        detected_tags = []
        if negative_matches: 
            detected_tags.extend(list(negative_matches)[:5]) #limit to 5 tags 

        if positive_matches: 
            detected_tags.extend(list(positive_matches)[:3]) 

        return {
            "sentiment_score": sentiment_score, 
            "detected_tags": detected_tags, 
            "crisis_flag": crisis_flag 
        } 
    
    #detects mental health patterns from historical user data, analyses correlation between sleep, mood, exercise and journaling 

    MIN_DATA_POINTS = 7 #min 1 week data 

    #normalize data and mood to same range 
    def __init__(self): 
        self.scalaer = StandardScaler() 

    #main pattern analysis func, runs all pattern detectors 
    def analyze_user_patterns(self, entries: list[dict]) -> list[dict]: 
        if len(entries) < self.MIN_DATA_POINTS: 
            return []   #not enough data for meaningful patterns 
        
        #convert to dataframe for vectorized operations 
        df = pd.DataFrame(entries) 
        df['created_at'] = pd.to_datetime(df['created_at'])     #parse dates 
        df = df.sort_values('created_at')   #Sort chronologically 

        insights = [] 

        #run all pattern detectors 
        #return none if no pattern is detected 
        patterns = [
            self._detect_mood_trend(df), 
            self._detect_sleep_mood_correlation(df), 
            self._detect_anxiety_escalation(df), 
            self._detect_exercise_impact(df), 
            self._detect_weekly_cycles(df), 
        ] 

        #filter out none results and sort by confidence 
        insights = [p for p in patterns if p is not None] 
        insights.sort(key=lambda x: x['confidence'], reverse=True) 

        return insights 
    
    #detects is mood is trending ip or down over the past 2 weeks 
    #liner regression to find the slope of the mood trend line 
    def _detect_mood_trend(self, df: pd.DataFrame) -> Optional[dict]: 
        #filter to entries with mood scores 
        mood_df = df[df['mood_score'].notna()].copy() 

        if len(mood_df) < self.MIN_DATA_POINTS: 
            return None 
        
        #create numeric time axis (days since 1st try) 
        mood_df['day_num'] = (
            mood_df['created_at'] - mood_df['created_at'].min()
        ).dt.days 

        X = mood_df['day_num'].values.reshape(-1, 1)    #feature matrix 
        Y = mood_df['mood_score'].values 

        #fit linear regression: mood = slope * day + intercept 
        model = LinearRegression() 
        model.fit(X, Y) 

        slope = model.coef_[0]  #Rate of mood change/day 
        r_squared = model.score(X, Y)   #how well the line fits the data (0-1) 

        #only report the trend if the fit is good enough ((R^2) > 0.3) 
        #Low (R^2) means the data is too noisy to call it a real trend 
        if abs (r_squared) < 0.3: 
            return None 
        
        #Determine trend direction and confidence 
        trend_direction = "improving" if slope > 0 else "declining" 
        confidence = round(mmin(abs(slope) * r_squared, 1.0), 3) 

        if abs(slope) < 0.05:    #<0.05 mood points/day is negligible 
            return None 
        
        return {
            "pattern_type": "mood_trend", 
            "confidence": confidence, 
            "insight_data": {
                "trend": trend_direction, 
                "slope_per_day": round(slope, 4), 
                "r_squared": round(r_squared, 3), 
                "recommendation": (
                    "Your mood has been improving" 
                    if trend_direction == "improving" 
                    else "Your mood has been declining recently" 
                )
            }
        }
    
    def _detect_sleep_mood_correlation(self, df: pd.DataFrame) -> Optional[dict]: 
        #calculates pearson correlation between sleep hours and mood 

        #only use rows where both sleep and mood are recorded 
        valid_df = df[df['sleep_hours'].notna() & df['mood_score'].notna()] 

        if len(valid_df) < self.MIN_DATA_POINTS: 
            return None 
        
        #