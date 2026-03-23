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
        self.scaler = StandardScaler() 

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
        confidence = round(min(abs(slope) * r_squared, 1.0), 3) 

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
    
    #calculates pearson correlation between sleep hours and mood 
    def _detect_sleep_mood_correlation(self, df: pd.DataFrame) -> Optional[dict]: 

        #only use rows where both sleep and mood are recorded 
        valid_df = df[df['sleep_hours'].notna() & df['mood_score'].notna()] 

        if len(valid_df) < self.MIN_DATA_POINTS: 
            return None 
        
        #scipy.stats.pearsonr returns (correlation, p_value) 
        #p_value < 0.5 means the correlation is statistically significant 
        correlation, p_value = stats.pearsonr(
            valid_df['sleep_hours'].astype(float), 
            valid_df['mood_Score'].astype(float)
        ) 

        #only report if significant as per stat AND moderate correlation 
        if p_value > 0.05 or abs(correlation) < 0.3: 
            return None 
        
        optimal_sleep = valid_df.groupby(
            pd.cut(valid_df['sleep_hours'], bins=[0, 5, 6, 7, 8, 9, 24]) 
        )['mood_score'].mean().idxmax() 

        return {
            "pattern_type": "sleep_mood_correlation", 
            "confidence": round(abs(correlation), 3), 
            "insight_data": {
                "correlation": round(correlation, 3), 
                "p_value": round(p_value, 4), 
                "insight": (
                    f"Sleep strongly affects your mood(correlation: {correlation: .2f}). "
                ), 
                "recommendation": (
                    "Prioritize consistent sleep as your primary mood regulation strategy and aim for 7-9 hrs as per your personal data. "
                )
            }
        } 
    
    #detects is anxiety related words are increasing in journal entries, by comparing them with the current and past week(s). 
    #catches gradual escalation that the user(s) might not be noticing. 
    def _detect_anxiety_escalation(self, df: pd.DataFrame) -> Optional[dict]: 
        if 'detected_tags' not in df.columns: 
            return None 
        
        anxiety_words = {"anxious", "panic", "worried"} 

        #calc anxiety word count per entry 
        df['anxiety_count'] = df['detected_Tags'].apply(
            lambda tags: len(set(tags or []) & anxiety_words) 
        )   #.apply() runs a function on each row 

        if df['anxiety_count'].sum() == 0: 
            return None     #no anxiety detected at all 
        
        #split into current week vs previous week 
        midpoint = len(df) // 2 
        current_avg = df.iloc[midpoint:]['anxiety_count'].mean() 
        previous_avg = df.iloc[:midpoint]['anxiety_count'].mean() 

        if previous_avg == 0: 
            return None 
        
        #current increase in anxiety language 
        current_increase = ((current_avg - previous_avg) / previous_avg) * 100

        if current_increase < 50:   #<50% increase = !significant 
            return None 
        
        return {
            "pattern_type": "anxiety_escalation",
            "confidence": round(min(current_increase / 200, 1.0), 3), 
            "insight_data": {
                "current_increase": round(current_increase, 1), 
                "recommendation": (
                    "an increase in anxiety related language has been detected. Need therapy!!!" 
                ), 
                "resources": ["therapist_finder"] 
            }
        }
    
    #determines is days with exercise correlate with better mood 
    #point-biserial correlation: binary (exercised.didn't) vs continuous (mood) 
    def _detect_Exercise_impact(self, df: pd.DataFrame) -> Optional[dict]: 
        valid_df = df[df['exercise_minutes'].notna() & df['mood_score'].notna()].copy() 

        if len(valid_df) < self.MIN_DATA_POINTS: 
            return None 
        
        #binary: 1 if exercised (>= 30 min(WHO recommended as min)), 0 if otherwise 
        valid_df['exercised'] = (valid_df['exercise_minutes'] >= 30).astype(int) 

        exercise_days_mood = valid_df[valid_df['exercised'] == 1]['mood_score'].mean() 
        no_exercise_days_mood = valid_df[valid_df['exercised'] == 0]['mood_score'].mean() 

        mood_difference = exercise_days_mood - no_exercise_days_mood 

        if abs(mood_difference) < 1.0:   #negligible 
            return None 
        
        correlation, p_value = stats.pointbiserialr(
            valid_df['exercised'], 
            valid_df['mood_score'].astype(float) 
        ) 

        if p_value > 0.05: 
            return None 
        
        return {
            "pattern_type": "exercise_impact",
            "confidence": round(abs(correlation), 3),
            "insight_data": {
                "mood with exercise": round(exercise_days_mood, 3),
                "mood without exercise": round(no_exercise_days_mood, 2),
                "mood_boost": round(mood_difference, 2), 
                "insight": (
                    f"Exercise has a significant impact on your mood (correlation: {correlation: .2f}). "
                ),
                "recommendation": (
                    "Incorporate regular exercise into your routine to boost your mood. "
                )
            }
        } 
    
    #detect day of week mood patterns, e.g. consistently worse on mondays, better on weekends
    def _detect_weekly_cycles(self, df: pd.DataFrame) -> Optional[dict]: 
       valid_df = df[df['mood_score'].notna()].copy() 

       #min 2 weeks needed to detect weekly patterns 
       if len(valid_df) < 14: 
           return None 
       
       valid_df['day_of_week'] = valid_df['created_at'].dt.day_name() 

       #mood scores grouped by day of week 
       day_groups = [group['moood_score'].values 
                     for _, group in valid_df.groupby('day_of_week')
                     if len(group) >= 2] 
       
       if len(day_groups) < 3: 
           return None     #not enough data for multiple days 
       
       #oneway ANOVA test to see if mood differs significantly across days 
       f_stat, p_value = stats.f_oneway(*day_groups) 

       if p_value > 0.05: 
              return None     #no significant difference between days 
       
       #find besta nd worst days 
       day_means = valid_df.groupby('day_of_week')['mood_score'].mean() 
       best_day = day_means.idxmax() 
       worst_day = day_means.idxmin() 

       return {
              "pattern_type": "weekly_cycles", 
              "confidence": round(1 - p_value, 3), 
              "insight_data": {
                "best_day": best_day, 
                "worst_day": worst_day, 
                "day_avg": day_means.round(2).to_dict(),
                "insight": (
                     f"Your mood varies across the week with {best_day}s being the best and {worst_day}s being the worst. "
                ), 
                "recommendation": (
                     f"Consider scheduling more enjoyable activities on {worst_day}s and leveraging your better mood on {best_day}s for productivity or socializing. "
                )
              }
       }