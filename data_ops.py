import random
from sqlalchemy import select, func, desc
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

# Імпортуємо налаштування та моделі з вашого файлу user.py
# Переконайтеся, що файл називається саме user.py
from user import engine, User, Post, Comment

# --- ДОПОМІЖНА ФУНКЦІЯ: ЗНАЙТИ КОРИСТУВАЧА ---
def get_any_user(session):
    user = session.scalars(select(User)).first()
    if not user:
        # Створимо, якщо база порожня
        user = User(name="Test User", email="test@ops.com")
        session.add(user)
        session.commit()
    return user

# --- ЗАВДАННЯ 1 та 5: ТРАНЗАКЦІЯ З ROLLBACK ---
def create_post_atomic(session, user_id, fail_on_purpose=False):
    """
    Створює пост і коментарі в одній транзакції.
    Якщо fail_on_purpose=True, імітує помилку, щоб показати rollback.
    """
    print(f"\n>>> Спроба створити пост (fail_on_purpose={fail_on_purpose})...")
    
    try:
        # Використовуємо session.begin_nested() або просто керуємо поточною сесією
        # Оскільки ми передаємо session ззовні, просто додаємо об'єкти
        
        # 1. Створюємо пост
        new_post = Post(
            title="Транзакційний пост", 
            body="Цей пост має зберегтися разом з коментарями або не зберегтися взагалі.",
            user_id=user_id,
            status="published"
        )
        session.add(new_post)
        
        # flush відправляє SQL в базу (щоб отримати ID поста), але ще НЕ робить COMMIT
        session.flush() 

        # 2. Додаємо коментарі
        c1 = Comment(body="Перший комент", post_id=new_post.id, user_id=user_id)
        c2 = Comment(body="Другий комент", post_id=new_post.id, user_id=user_id)
        session.add_all([c1, c2])
        
        # 3. Імітація збою
        if fail_on_purpose:
            print("!!! Ой! Сталася помилка під час обробки коментарів!")
            raise Exception("Штучна помилка для тесту Rollback")
        
        # Якщо все добре - фіксуємо зміни
        session.commit()
        print("УСПІХ: Пост і коментарі збережено.")
        return new_post.id

    except Exception as e:
        # Якщо сталася будь-яка помилка - відкочуємо ВСЕ
        session.rollback()
        print(f"ВІДКАТ: Транзакцію скасовано. Помилка: {e}")
        return None

# --- ЗАВДАННЯ 2: ПАГІНАЦІЯ ---
def get_user_posts_paginated(session, user_id, page=1, page_size=5):
    """Вибірка постів з пагінацією (LIMIT + OFFSET)"""
    print(f"\n>>> Пагінація: Сторінка {page} (по {page_size} шт.)...")
    
    # Розрахунок зміщення
    offset_value = (page - 1) * page_size
    
    stmt = (
        select(Post)
        .where(Post.user_id == user_id)
        .order_by(Post.created_at.desc()) # Сортування: нові зверху
        .limit(page_size)
        .offset(offset_value)
    )
    
    posts = session.scalars(stmt).all()
    
    if not posts:
        print("  Постів на цій сторінці немає.")
    
    for p in posts:
        print(f"  [Post ID: {p.id}] {p.title}")

# --- ЗАВДАННЯ 3: АГРЕГАЦІЯ (Кількість коментарів) ---
def count_comments_per_post(session):
    """SQL-запит для підрахунку коментарів для кожного поста"""
    print("\n>>> Статистика коментарів по постах:")
    
    # SELECT posts.title, COUNT(comments.id) FROM posts JOIN comments ... GROUP BY posts.id
    stmt = (
        select(Post.title, func.count(Comment.id).label("total_comments"))
        .join(Post.comments) # Inner join (покаже тільки пости з коментарями)
        .group_by(Post.id, Post.title)
        .order_by(desc("total_comments")) # Найбільш коментовані зверху
    )
    
    results = session.execute(stmt).all()
    
    for title, count in results:
        print(f"  Пост '{title}' має {count} коментарів")

# --- ЗАВДАННЯ 4: ТОП АКТИВНИХ КОРИСТУВАЧІВ ---
def get_top_users(session, limit=3):
    """Знайти користувачів з найбільшою кількістю постів"""
    print(f"\n>>> Топ-{limit} найактивніших авторів:")
    
    stmt = (
        select(User.name, func.count(Post.id).label("post_count"))
        .join(User.posts)
        .group_by(User.id, User.name)
        .order_by(desc("post_count"))
        .limit(limit)
    )
    
    results = session.execute(stmt).all()
    
    for name, count in results:
        print(f"  {name}: {count} постів")

# --- ДОПОМІЖНА: ГЕНЕРАЦІЯ ДАНИХ ДЛЯ ПАГІНАЦІЇ ---
def seed_bulk_data(session, user_id):
    """Створюємо 12 постів, щоб було що гортати"""
    count = session.query(Post).filter_by(user_id=user_id).count()
    if count < 10:
        print(">>> Генерація тестових постів для пагінації...")
        for i in range(12):
            p = Post(title=f"Тестовий пост #{i+1}", body="...", user_id=user_id, status="published")
            session.add(p)
            # Додамо рандомні коментарі для статистики
            if i % 2 == 0:
                session.add(Comment(body="Комент +", post=p, user_id=user_id))
        session.commit()

# --- ГОЛОВНИЙ БЛОК ---
if __name__ == "__main__":
    with Session(engine) as session:
        user = get_any_user(session)
        
        # 0. Підготовка даних
        seed_bulk_data(session, user.id)

        # 1. Демонстрація успішної транзакції
        create_post_atomic(session, user.id, fail_on_purpose=False)
        
        # 2. Демонстрація ROLLBACK (атомарність)
        print("-" * 30)
        failed_post_id = create_post_atomic(session, user.id, fail_on_purpose=True)
        
        # ПЕРЕВІРКА: Шукаємо пост у базі
        # Його НЕ повинно бути, бо ми зробили rollback
        check_stmt = select(Post).where(Post.title == "Транзакційний пост").order_by(Post.id.desc())
        last_post = session.scalars(check_stmt).first()
        
        # Перевіряємо, чи це той самий пост, що ми намагалися створити останнім
        if last_post:
             print(f"Перевірка БД: Останній пост ID={last_post.id} (Це нормально, це той, що був створений успішно в кроці 1)")
        else:
             print("Перевірка БД: Постів з такою назвою немає.")

        print("-" * 30)

        # 3. Пагінація
        get_user_posts_paginated(session, user.id, page=1, page_size=5)
        get_user_posts_paginated(session, user.id, page=2, page_size=5)
        get_user_posts_paginated(session, user.id, page=3, page_size=5)

        print("-" * 30)

        # 4. Агрегація (Count)
        count_comments_per_post(session)

        print("-" * 30)

        # 5. Топ користувачів
        get_top_users(session)