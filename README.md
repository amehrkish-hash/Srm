# سامانه دستیار هوشمند SRM پارس فولاد سبزوار

این مخزن شامل داشبورد Streamlit، ابزارهای مدیریت موجودی و تأمین‌کنندگان و عامل گفت‌وگویی LangGraph است. داده‌های همراه پروژه **نمونه و غیرواقعی** هستند و نباید به‌عنوان اطلاعات عملیاتی شرکت ارائه شوند.

## پیش‌نیازها

- Python 3.11 یا 3.12 توصیه می‌شود.
- نصب وابستگی‌ها با `pip install -r requirements.txt`.
- برای دموی آفلاین از requirements-demo.txt استفاده کنید؛ برای اجرای مدل زبانی زنده، requirements.txt و کلید API نیاز است.

## نصب و اجرای محلی

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

### Linux / macOS

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

فایل `.env` را باز کنید و برای مدیر اول یک رمز اختصاصی حداقل ۱۲ نویسه‌ای قرار دهید. مقدار نمونه `CHANGE-ME...` عمداً معتبر نیست و حسابی ایجاد نمی‌کند. از قرار دادن فایل `.env` یا کلید API در GitHub خودداری کنید.

```env
LLM_PROVIDER=demo
SRM_DEMO_MODE=true
SRM_ADMIN_USERNAME=admin
SRM_ADMIN_PASSWORD=PASTE-A-UNIQUE-12-CHAR-OR-LONGER-PASSWORD-HERE
SRM_SESSION_TTL_MINUTES=60
```

سپس:

```bash
streamlit run app/dashboard/main_dashboard.py
```

مرورگر معمولاً روی `http://localhost:8501` باز می‌شود. در اولین اجرا جداول و داده‌های نمایشی فقط وقتی ساخته می‌شوند که مجموعه داده موجود خالی باشد. اجرای دوباره seed داده‌های موجود را حذف نمی‌کند.

### اجرای دمو با Docker

بعد از ساخت و اصلاح فایل `.env`:

```bash
docker compose up --build -d
```

سپس `http://localhost:8501` را باز کنید. برای توقف:

```bash
docker compose down
```

داده‌ها در volume پایدار Docker نگه‌داری می‌شوند. پورت فقط روی `127.0.0.1` میزبان منتشر می‌شود؛ برای دسترسی سازمانی، آن را پشت reverse proxy با HTTPS قرار دهید و پورت را مستقیماً روی اینترنت باز نکنید.

## حساب‌ها و نقش‌ها

نقش‌ها:

- `admin`: داشبورد کامل، مدیریت کاربر و عملیات مدیریتی.
- `purchasing`: داشبورد، چت، موجودی، پیشنهاد خرید و تأمین‌کنندگان.
- `warehouse`: داشبورد، چت و مشاهده موجودی.
- `viewer`: مشاهده داشبورد و چت.

مدیر اولیه در اولین شروع، فقط با متغیرهای محیطی صریح و رمز غیرنمونه ساخته می‌شود. برای ایجاد حساب‌های بعدی از ترمینال سرور استفاده کنید:

```bash
python -m app.auth.cli create-user buyer01 --role purchasing
python -m app.auth.cli create-user warehouse01 --role warehouse
python -m app.auth.cli list-users
python -m app.auth.cli set-password buyer01
python -m app.auth.cli disable-user buyer01
python -m app.auth.cli enable-user buyer01
```

رمزها با PBKDF2-HMAC-SHA256، salt تصادفی و مقایسه زمان‌ثابت بررسی می‌شوند. نشست‌های Streamlit در سمت سرور نگه‌داری شده و پس از مهلت تنظیم‌شده منقضی می‌شوند. برنامه از JWT استفاده نمی‌کند؛ هیچ API مبتنی بر Bearer token در نسخه فعلی ارائه نشده است.

برای حالت هوش مصنوعی زنده، وابستگی‌های کامل را نیز نصب کنید: `pip install -r requirements.txt`.\n\n## حالت نمایشی و حالت زنده هوش مصنوعی

### دمو بدون کلید API

```env
LLM_PROVIDER=demo
SRM_DEMO_MODE=true
```

در این حالت چت با چند قاعده ساده و داده‌های نمونه محلی کار می‌کند. این حالت **مدل زبانی واقعی نیست** و برای دموکردن رابط و گزارش‌های نمونه است.

### OpenAI

```env
LLM_PROVIDER=openai
SRM_DEMO_MODE=false
OPENAI_API_KEY=your-secret-key
OPENAI_MODEL=gpt-4o
```

### DeepSeek

```env
LLM_PROVIDER=deepseek
SRM_DEMO_MODE=false
DEEPSEEK_API_KEY=your-secret-key
DEEPSEEK_MODEL=deepseek-chat
DEEPSEEK_BASE_URL=https://api.deepseek.com
```

## داده و پایگاه‌داده

پیش‌فرض SQLite در مسیر `data/srm_agent.db` و مستقل از پوشه‌ای است که دستور اجرا از آن فراخوانی می‌شود. برای استفاده واقعی، قبل از استقرار از پایگاه‌داده پشتیبانی‌شده در محیط هدف، بکاپ‌گیری و migration استفاده کنید. در تغییرات فعلی، بذرگذاری داده‌ها غیرمخرب است.

مبالغ موجودی و پیشنهادهای خرید بر اساس ارز ثبت‌شده برای هر قلم گروه‌بندی می‌شوند؛ ارزهای مختلف بدون نرخ تبدیل با هم جمع نمی‌شوند. ابزارهای مکالمه فقط‌خواندنی هستند. باز‌محاسبه نقطه سفارش یک عملیات جداگانه است و در داشبورد فقط به مدیر نمایش داده می‌شود.

## تست‌ها و کنترل کیفیت

```bash
python -m compileall -q app main.py
pytest -q
```

## نکات استقرار قبل از تحویل عملیاتی

1. داده‌های نمونه را با داده‌های واقعی تأییدشده جایگزین کنید.
2. از HTTPS پشت reverse proxy استفاده کنید؛ Streamlit را مستقیم روی اینترنت عمومی منتشر نکنید.
3. پشت reverse proxy، محدودیت تلاش ورود، محدودسازی نرخ، هدرهای امنیتی و محدودیت شبکه را فعال کنید.
4. `.env` را فقط در secret store محیط اجرا نگه دارید و دسترسی فایل را محدود کنید.
5. برای محیط سازمانی با SSO، ترجیحاً OIDC/IdP سازمان را به‌عنوان هویت‌سنج متصل کنید و نقش‌ها را سمت سرور نگاشت کنید.
6. قبل از تحویل، با کارفرما ماتریس نقش‌ها، منبع داده، ارز، واحدهای اندازه‌گیری، فرمول نقطه سفارش و مجوز تغییرات را تأیید کنید.

## ساختار کلیدی

- `app/auth/`: هش رمز، ورود، مدیریت کاربران و CLI
- `app/dashboard/main_dashboard.py`: داشبورد و کنترل نقش
- `app/agent/srm_agent.py`: LangGraph agent و حالت آفلاین demo
- `app/tools/srm_tools.py`: توابع گزارش‌گیری و محاسبات SRM
- `app/database/`: مدل‌ها، اتصال و داده‌های نمایشی
- `tests/`: تست‌های امنیت پایه
