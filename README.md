# JitunBD

JitunBD হলো একটি responsive, Bangla-first giveaway ডেমো ওয়েবসাইট। প্রকল্পটি স্ট্যাটিক ফাইল দিয়ে তৈরি এবং GitHub Pages বা যেকোনো সাধারণ ওয়েব সার্ভারে চালানো যায়।

## চালানো

```bash
python3 -m http.server 4173
```

ব্রাউজারে `http://localhost:4173` খুলুন।

## GitHub Pages

Repository-এর **Settings → Pages** section-এ:

1. **Source** হিসেবে **GitHub Actions** বেছে নিন।
2. `.github/workflows/pages.yml` workflow টি main branch-এ স্বয়ংক্রিয়ভাবে deploy করবে।

Deployment শেষ হলে লাইভ URL সাধারণত:

```text
https://mrbsocialofficial.github.io/bangladesh-govt-bd/
```

## Backend ও Admin Panel

Production-style local server চালাতে:

```bash
export ADMIN_USERNAME="admin"
export ADMIN_PASSWORD="একটি-শক্তিশালী-পাসওয়ার্ড"
python3 server.py
```

তারপর `http://localhost:4173` এবং `http://localhost:4173/admin.html` খুলুন।

Backend SQLite ব্যবহার করে অংশগ্রহণ সংরক্ষণ এবং লগইন করা admin-এর জন্য entries ও draw endpoint দেয়।

Docker দিয়ে চালাতে:

```bash
docker build -t jitunbd .
docker run --rm -p 4173:4173 \
  -e ADMIN_USERNAME=admin \
  -e ADMIN_PASSWORD='একটি-শক্তিশালী-পাসওয়ার্ড' \
  -e SECURE_COOKIES=false \
  -v jitunbd-data:/data \
  jitunbd
```

Production host (হোস্টিং, HTTPS এবং persistent disk) ব্যবহারের সময় `.env.example` অনুযায়ী environment variable সেট করুন। SMS পাঠানোর জন্য `SMS_WEBHOOK_URL`-এ JSON গ্রহণযোগ্য SMS service endpoint দিন; webhook payload `{ "phone": "...", "code": "..." }`।

BulksmsBD ব্যবহার করতে environment variables:

```text
SMS_PROVIDER=bulksmsbd
SMS_API_URL=<provider-এর API URL>
SMS_API_KEY=<provider API key>
SMS_SENDER_ID=<approved sender ID>
```

API key ও password source code বা GitHub repository-তে রাখবেন না।

### Render deployment

1. GitHub repository Render-এ connect করুন।
2. **Blueprint** নির্বাচন করে `render.yaml` detect করুন।
3. Render Dashboard-এ `ADMIN_PASSWORD` এবং `SMS_WEBHOOK_URL` সেট করুন।
4. Persistent disk active হবে এবং SQLite data `/data/jitunbd.sqlite3`-এ থাকবে।

### Backup ও monitoring

```bash
python3 backup.py backup /data/jitunbd.sqlite3
python3 backup.py restore /data/jitunbd.sqlite3 jitunbd-YYYYMMDD-HHMMSS.sqlite3
curl -f https://your-domain/api/health
```

Production backup scheduling এবং off-site encryption Render disk snapshot বা external object storage দিয়ে করতে হবে।

## মূল ফাইল

- `index.html` - পেজের HTML এবং কনটেন্ট
- `styles.css` - responsive ডিজাইন এবং চলমান গিভঅ্যাওয়ে কার্ড
- `script.js` - ফিল্টার, countdown, অংশগ্রহণ modal এবং local-storage ডেমো
- `jitunbd.py` - JitunBD ডেমো/ক্যাম্পেইন তথ্য দেখানোর terminal interface
- `favicon.svg` - সাইটের favicon
- `__main__.py` - Python module entrypoint

## বৈশিষ্ট্য

- Bangla interface
- মোবাইল ও ডেস্কটপ responsive layout
- ক্যাশ, ফোন এবং ভাউচার ক্যাটাগরি ফিল্টার
- জীবন্ত countdown
- অংশগ্রহণ ফর্ম
- ডেমো ডেটা browser local storage-এ সংরক্ষণ

## নিরাপত্তা ও সীমাবদ্ধতা

এটি একটি ডেমো। কোনো অর্থ প্রদান, বিজয়ী নির্বাচন বা পুরস্কারের নিশ্চয়তা দেওয়া হয় না। অংশগ্রহণকারীর তথ্য server/database-এ পাঠানো বা সংরক্ষণ করা হয় না। প্রোডাকশন ব্যবহারের আগে identity verification, OTP, server-side validation, privacy policy এবং terms of service যোগ করতে হবে।

## License

GPL-3.0 license; দেখুন `LICENSE`।
