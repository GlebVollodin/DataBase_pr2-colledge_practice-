from sqlalchemy import select
from user import engine, Session, Post, User

def test_migration():
    with Session(engine) as session:
        print(">>> Перевірка нових полів...")
        
        # 1. Обираємо будь-який існуючий пост
        post = session.scalars(select(Post)).first()
        if post:
            # Спробуємо записати значення у нове поле
            print(f"Поточні перегляди: {post.views}")
            post.views += 10
            session.commit()
            print(f"Оновлені перегляди: {post.views}")
        
        # 2. Перевірка CheckConstraint (спроба записати від'ємне число)
        try:
            print(">>> Тест Constraint (спроба задати -5 переглядів)...")
            post.views = -5
            session.commit()
        except Exception as e:
            print("Успіх! База даних відхилила некоректні дані.")
            session.rollback() # Відкочуємо помилкову транзакцію

if __name__ == "__main__":
    test_migration()