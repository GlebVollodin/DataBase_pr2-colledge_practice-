import uuid
from typing import List, Optional
from datetime import datetime
from urllib.parse import quote_plus
from sqlalchemy import Index, CheckConstraint
from URL_password import DATABASE_URL

# Імпорти SQLAlchemy 2.x
from sqlalchemy import String, Integer, ForeignKey, DateTime, Boolean, select, func, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, Session

# --- 1. НАЛАШТУВАННЯ ПІДКЛЮЧЕННЯ ---
# Замініть цей рядок на ваші дані з Neon/ElephantSQL
# Приклад: "postgresql+psycopg://user:password@host:port/database_name"

DATABASE_URL = f"{DATABASE_URL}"

engine = create_engine(DATABASE_URL, echo=True)

# --- 2. МОДЕЛІ (згідно з ER-діаграмою) ---
class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"

    # id: serial «PK»
    id: Mapped[int] = mapped_column(primary_key=True)
    
    # public_id: uuid «UNIQUE»
    public_id: Mapped[str] = mapped_column(String, unique=True, default=lambda: str(uuid.uuid4()))
    
    # email: text «UNIQUE»
    email: Mapped[str] = mapped_column(String, unique=True)
    
    # name: text
    name: Mapped[Optional[str]] = mapped_column(String)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True) # Soft delete

    # Зв'язки
    posts: Mapped[List["Post"]] = relationship(back_populates="user")
    comments: Mapped[List["Comment"]] = relationship(back_populates="user")

    def __repr__(self) -> str:
        return f"User(id={self.id}, email={self.email})"
    
    __table_args__ = (
        Index('idx_user_name', 'name'),
    )

class Post(Base):
    __tablename__ = "posts"

    # id: serial «PK»
    id: Mapped[int] = mapped_column(primary_key=True)
    
    # public_id: uuid «UNIQUE»
    public_id: Mapped[str] = mapped_column(String, unique=True, default=lambda: str(uuid.uuid4()))
    
    # user_id: int «FK users.id»
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    
    title: Mapped[str] = mapped_column(String)
    body: Mapped[str] = mapped_column(String)
    
    # status: text «ENUM draft|published»
    status: Mapped[str] = mapped_column(String, default="draft")
    
    # version_id: int «optimistic lock»
    version_id: Mapped[int] = mapped_column(Integer, default=1)
    
    # comments_count: int = 0 «denorm»
    comments_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    # Зв'язки
    user: Mapped["User"] = relationship(back_populates="posts")
    comments: Mapped[List["Comment"]] = relationship(back_populates="post")

    def __repr__(self) -> str:
        return f"Post(id={self.id}, title={self.title})"
    
    views: Mapped[int] = mapped_column(Integer, default=0)

    # ДОДАЄМО ОБМЕЖЕННЯ (Constraint): views >= 0
    __table_args__ = (
        CheckConstraint('views >= 0', name='check_views_positive'),
    )

class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    
    # post_id: int «FK posts.id»
    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id"))
    
    # user_id: int «FK users.id»
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    
    body: Mapped[str] = mapped_column(String)
    
    # is_pinned: boolean = false
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    # Зв'язки
    post: Mapped["Post"] = relationship(back_populates="comments")
    user: Mapped["User"] = relationship(back_populates="comments")

# --- 3. ЛОГІКА ЗАПУСКУ ---
def main():
    # 1. Створення таблиць
    print(">>> Створення таблиць...")
    Base.metadata.create_all(engine)
    print(">>> Таблиці створено (або вже існують).")

    with Session(engine) as session:
        # 2. Створення даних
        print("\n>>> Додаємо тестові дані...")
        
        # Створюємо користувача з унікальним email (щоб не було помилок при перезапуску)
        unique_email = f"student_{uuid.uuid4().hex[:4]}@university.edu"
        user = User(name="Олексій", email=unique_email)
        session.add(user)
        session.commit() # Коміт, щоб отримати ID

        # Створюємо пост
        post = Post(
            title="Моя практична робота",
            body="Опис ER-діаграми та підключення до Neon",
            status="published",
            user_id=user.id
        )
        session.add(post)
        session.commit()

        # Створюємо коментар
        comment = Comment(
            body="Це працює!",
            post_id=post.id,
            user_id=user.id,
            is_pinned=True
        )
        session.add(comment)
        
        # Оновлюємо лічильник коментарів (denorm field з діаграми)
        post.comments_count += 1
        session.commit()
        
        print(f"Створено: User ID={user.id}, Post ID={post.id}, Comment ID={comment.id}")

        # 3. Вибірка даних (Select)
        print("\n>>> Вибірка постів користувача:")
        stmt = select(Post).where(Post.user_id == user.id)
        posts = session.scalars(stmt).all()
        for p in posts:
            print(f"Пост: {p.title}, Коментарів: {p.comments_count}, Статус: {p.status}")

        # 4. Оновлення даних (Update)
        print("\n>>> Оновлення імені користувача...")
        user.name = "Олексій Програміст"
        session.commit()
        print(f"Нове ім'я: {user.name}")

        # 5. Видалення коментаря (Delete)
        print("\n>>> Видалення коментаря...")
        session.delete(comment)
        # Зменшуємо лічильник назад
        post.comments_count -= 1 
        session.commit()
        print("Коментар видалено.")

if __name__ == "__main__":
    main()