from app import app, db, Habit, HabitLog, Reflection
from datetime import date, timedelta
import random

def seed_data():
    with app.app_context():
        # 1. Get your user (assuming ID 1, adjust as needed)
        user_id = 1 
        habits = Habit.query.filter_by(habits_user_id=user_id).all()
        
        if not habits:
            print("No habits found. Create habits in the UI first!")
            return

        today = date.today()
        
        # 2. Loop back 30 days
        for i in range(30):
            log_date = today - timedelta(days=i)
            
            # Simulate logs for each habit with an 80% success rate
            for habit in habits:
                if random.random() > 0.2:  # 80% chance of completion
                    # Check if log already exists to avoid UniqueConstraint errors
                    exists = HabitLog.query.filter_by(logs_habit_id=habit.habits_id, logs_date=log_date).first()
                    if not exists:
                        db.session.add(HabitLog(logs_habit_id=habit.habits_id, logs_date=log_date))
            
            # Simulate daily reflections
            ref_exists = Reflection.query.filter_by(reflections_user_id=user_id, reflections_date=log_date).first()
            if not ref_exists:
                db.session.add(Reflection(
                    reflections_user_id=user_id,
                    reflections_date=log_date,
                    reflections_mood_score=random.randint(5, 10),
                    reflections_energy_level=random.randint(4, 9),
                    reflections_notes="Automated test data"
                ))
        
        db.session.commit()
        print("Successfully simulated 30 days of data!")

if __name__ == "__main__":
    seed_data()