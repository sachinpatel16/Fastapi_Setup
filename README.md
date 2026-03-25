# FastAPI Auth Boilerplate

A production-ready, highly modular FastAPI boilerplate focused on secure authentication, modern asynchronous patterns, and clean architecture.

## 🚀 Core Features

- **⚡ Async Everything**: Built on SQLAlchemy 2.x and `asyncpg` for maximum PostgreSQL performance.
- **🔐 Advanced JWT Auth**: Dual-token strategy (short-lived access token + long-lived refresh token).
- **🛡️ Revocable Sessions**: Tokens are tracked in Redis, allowing true immediate logout and session invalidation.
- **☁️ Storage Abstraction**: Seamlessly swap between local file storage (for Dev) and AWS S3 (for Prod) with zero code changes.
- **🗄️ Redis Caching**: Pre-configured `redis.asyncio` client for rate limiting and token blacklisting.
- **📧 Email Flows**: Built-in logic for user registration verification and secure password resets.
- **🧱 Auto-CRUD**: Generic `CRUDBase` class gives every new module automatic create/read/update/delete operations.
- **📏 Standardised API**: Every endpoint returns a predictable `APIResponse[T]` envelope (`{success, data, message}`).
- **🐳 Docker Ready**: `docker-compose.yml` included for instant PostgreSQL + Redis provisioning.

## 📁 Project Structure

```text
fastapi-auth-boilerplate/
├── app/
│   ├── main.py                    # App factory and entry point
│   ├── core/
│   │   ├── config.py              # Environment variables map (Pydantic Settings)
│   │   ├── security.py            # Password hashing & JWT generation
│   │   ├── dependencies.py        # Reusable Depends() injected into routes
│   │   ├── exceptions.py          # Custom HTTP exceptions + handlers
│   │   ├── responses.py           # Standard APIResponse wrapper
│   │   ├── cache.py               # Async Redis client
│   │   └── storage.py             # Abstract Local/S3 storage service
│   ├── db/
│   │   ├── session.py             # Async engine & get_db factory
│   │   ├── base.py                # DeclarativeBase + UUID/Timestamp Mixins
│   │   └── base_crud.py           # Generic CRUDBase class
│   └── modules/                   # 💡 ADD YOUR DOMAIN LOGIC HERE
│       ├── auth/                  # Login, Register, Renew Token
│       └── user/                  # Profile viewing and updating
├── migrations/                    # Alembic configurations
├── .env.example                   # Environment templates
└── requirements.txt               # Pinned dependencies
```

## 🛠️ Quick Start

### 1. Environment Setup
```bash
cp .env.example .env
# Edit .env and supply your desired POSTGRES_PASSWORD, SECRET_KEY, etc.
```

### 2. Start Services (PostgreSQL + Redis)
```bash
docker-compose up -d
```

### 3. Install Dependencies
```bash
python -m venv .venv

# Windows
.venv\Scripts\activate
# Mac/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 4. Database Migrations
**Note:** AI tools will not generate Alembic migration files for this project. When you change models in `app/db/` or `app/modules/`, run these commands manually:

```bash
# 1. Create a new migration script based on your model changes
alembic revision --autogenerate -m "initial_tables"

# 2. Apply the migration to the database
alembic upgrade head
```

### 5. Run the Application
```bash
uvicorn app.main:app --reload
```

Then visit the interactive docs at: **http://localhost:8000/docs**

## ✨ Understanding Key Concepts

### Dynamic Responses
To ensure all endpoints return the same JSON format, wrap responses in `APIResponse.ok()`:
```python
from app.core.responses import APIResponse

@router.get("/users/me")
async def get_me(user: User = Depends(get_current_user)):
    return APIResponse.ok(data=user, message="Profile fetched successfully")
```

### Role-Based Access Control (RBAC)
Protect endpoints cleanly using the `require_role` dependency:
```python
from app.core.dependencies import require_role

@router.delete("/users/{id}")
async def delete_user(admin: User = Depends(require_role("admin", "superadmin"))):
    pass
```

### Adding a New Module (e.g. `Posts`)
1. Create `app/modules/post/model.py` (inherit `Base, UUIDMixin, TimestampMixin`)
2. Create `app/modules/post/schemas.py`
3. Create `app/modules/post/crud.py`:
   ```python
   from app.db.base_crud import CRUDBase
   class PostCRUD(CRUDBase[Post, PostCreate, PostUpdate]): pass
   post_crud = PostCRUD(Post)
   ```
4. Create your endpoints in `router.py` and register it in `app/main.py`.
