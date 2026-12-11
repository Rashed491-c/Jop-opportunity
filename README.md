# نظام التقديم الذكي — الموقع المستقل

موقع ثابت على GitHub Pages، وبياناته في Firebase (Authentication + Firestore).

- `index.html`: النظام كاملًا (يُبنى من النسخة الأصلية بـ `sitebuild/build.py`).
- `config.js`: إعدادات Firebase العامة للمشروع (ليست سرية).
- `vendor/`: مكتبات Firebase JS SDK 10.14.1 (compat)، محفوظة محليًا.
- `firestore.rules.template`: قواعد الحماية. الدخول مسموح فقط للبريدين المحددين.

لا توجد كلمات مرور أو مفاتيح سرية في هذا المستودع.
