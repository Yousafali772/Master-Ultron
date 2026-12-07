# ULTRON – Personal & Business AI Voice Assistant (WebRyva)

Boss, yeh aapka complete **ULTRON AI Command Center** hai jo Personal Productivity, **WebRyva Agency**, **Shopify (The Panel Craft & Marblous)**, **Pakistan Dropshipping (HHC & AR)**, **Marketing**, **Website Health / SEO**, **Coding**, aur **Finance** ko ek jagah manage karta hai.

---

## 1. Windows Setup (Python + Frontend)

### Python Install Karein
1. [python.org](https://www.python.org/downloads/) se **Python 3.11+** (recommended 3.13) install karein.
2. Installation ke waqt **"Add python.exe to PATH"** tick zaroor karein.
3. Terminal / PowerShell mein check karein:
   ```powershell
   python --version
   pip --version
   ```

### Dependencies Install Karein
Project folder `master ultron` ke andar:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Frontend Build Karein (Node.js 20+)
```powershell
cd frontend
npm install
npm run build
cd ..
```

---

## 2. Google AI Studio se Gemini API Keys Hasil Karein

1. [Google AI Studio](https://aistudio.google.com/apikey) par jayein aur sign in karein.
2. **Create API key** par click karein.
3. Aap ek hi key Chat (`GEMINI_API_KEY`) aur Voice (`GEMINI_TTS_API_KEY`, `GEMINI_STT_API_KEY`) ke liye use kar sakte hain, ya alag-alag project keys bhi de sakte hain.

> **Model Note:** Legacy `gemini-2.5-flash` deprecated ho chuka hai, is liye ULTRON default mein current **`gemini-4-hydrogen`** (Chat), **`gemini-3.8-flash-tts`** (Voice TTS), aur **`gemini-3.5-transcribe`** (Speech-to-Text) use karta hai. Agar `.env` mein purana model likha ho to ULTRON safely `gemini-4-hydrogen` par route kar deta hai.

---

## 3. `.env` Aur Voice Name / Voice ID Setup

`.env.example` ko copy karke `.env` banayein (ya dashboard **Settings** page se directly save karein):

```env
GEMINI_API_KEY=your_chat_key
GEMINI_MODEL=gemini-4-hydrogen

GEMINI_TTS_API_KEY=your_voice_key
GEMINI_TTS_MODEL=gemini-3.8-flash-tts
GEMINI_TTS_VOICE_NAME=Charon
GEMINI_TTS_VOICE_ID=

GEMINI_STT_API_KEY=your_stt_key
GEMINI_STT_MODEL=gemini-3.5-transcribe
```

- **Prebuilt Voice Names:** `Charon`, `Kore`, `Puck`, `Zephyr`, `Fenrir`, `Aoede`, `Sulafat`, etc.
- **Custom Voice ID:** Agar aapne Google AI Studio Voice Design se custom voice banayi hai (`voice_...`), to `GEMINI_TTS_VOICE_ID` mein paste karein. Agar prebuilt voice name use kar rahe hain to `GEMINI_TTS_VOICE_ID` khali chhod dein.

---

## 4. Integrations Setup Guide

### Google OAuth (Gmail, Calendar, YouTube, Search Console, GA4)
1. [Google Cloud Console](https://console.cloud.google.com/) mein naya project banayein.
2. **Gmail API**, **Google Calendar API**, **YouTube Data API v3**, **Google Search Console API**, aur **Google Analytics Data API** enable karein.
3. **OAuth 2.0 Client ID** (Web application) banayein aur Authorized Redirect URI add karein:
   - Local: `http://localhost:8000/api/integrations/google/callback`
   - Production: `https://your-domain.onrender.com/api/integrations/google/callback`
4. `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, aur `YOUTUBE_API_KEY` Settings mein save karein, phir **Google OAuth Sign-In** button dabayein.

### Shopify (The Panel Craft & Marblous)
1. Har Shopify store ke **Settings → Apps and sales channels → Develop apps** mein jayein.
2. Custom App create karein aur Admin API scopes (`read_products`, `read_orders`, `read_inventory`, `read_fulfillments`) dein.
3. Store domain (`your-store.myshopify.com`) aur Admin API Access Token (`shpat_...`) dono stores ke liye alag-alag Settings mein save karein.

### Meta (Facebook Page & Ads) & LinkedIn
- **Meta:** [developers.facebook.com](https://developers.facebook.com/) se App ID, App Secret, Page Access Token, Page ID aur Ad Account ID save karein.
- **LinkedIn:** [linkedin.com/developers](https://www.linkedin.com/developers/) se Client ID, Client Secret, aur Redirect URI (`http://localhost:8000/api/integrations/linkedin/callback`) configure karke **LinkedIn OAuth Sign-In** karein.

### WordPress & Cloudflare
- **WordPress:** WordPress Admin → Users → Profile → **Application Passwords** se password generate karein aur Site URL + Username + Application Password save karein.
- **Cloudflare:** Cloudflare Dashboard → My Profile → API Tokens se Zone/DNS read token banakar save karein.

### Pakistan Dropshipping (HHC & AR)
- Agar supplier API URL aur Key available hain to Settings mein add karein aur **Sync** karein.
- Agar API available nahi hai to **Business Hub → PK Dropshipping → Import Supplier CSV** use karein ya products manually add karke live margin calculate karein.

---

## 5. `tasks.md` Kaise Edit Karein

Project root mein `tasks.md` aapka source of truth hai:
```markdown
## WebRyva Agency
- [ ] Client quotation bhejna | priority: high | due: 2026-12-10
```
Aap isay VS Code / Notepad mein directly edit kar sakte hain ya dashboard **Tasks** tab se add/toggle/delete kar sakte hain. ULTRON file change hote hi automatically reload kar leta hai.

---

## 6. ULTRON Locally Chalana & Voice Test Karna

Sirf ek command chalayein:
```powershell
python main.py
```
Phir browser mein kholein: `http://localhost:8000`
1. **Voice HUD** par jayein.
2. **Push to Talk** dabakar bolein (ya **Enable "Hey Ultron"** on karein).
3. Wake word **"Hey Ultron"** bolne par ULTRON jawab dega: *"Haan boss, boliye?"*
4. Yaad rakhne ke liye bolein/likhein: *"Yaad rakhna kal 4 baje client call hai"*.

---

## 7. Deployment: Render & Railway

### Option A: Render (Free / Low-Cost)
1. Code GitHub private repo par push karein (`.env` aur `.db` `.gitignore` ki wajah se push nahi honge).
2. [render.com](https://render.com/) par **New → Blueprint** select karein (repo mein `render.yaml` maujood hai).
3. Render dashboard mein apne API keys Environment Variables mein add karein (`GEMINI_API_KEY`, `ADMIN_PASSWORD`, etc.).
4. **Limitation:** Render Free web service 15 min inactivity par sleep hoti hai (background monitoring sirf jab service awake ho tab chalegi) aur Free PostgreSQL 90 din ke liye hoti hai. Always-on monitoring ke liye Starter plan (\$7/mo) use karein.

### Option B: Railway
1. [railway.app](https://railway.app/) par New Project → Deploy from GitHub repo select karein (`railway.json` & `Procfile` auto-detect honge).
2. Railway PostgreSQL plugin add karein (`DATABASE_URL` automatic set ho jata hai).
3. Variables tab mein `GEMINI_API_KEY`, `ADMIN_PASSWORD`, aur baqi API keys add karein.
4. Railway automatic **HTTPS** deta hai jo Mobile Mic & PWA ke liye zaroori hai.

---

## 8. Android aur iPhone par App Ki Tarah Install Karna (PWA)

1. Deployed HTTPS URL (`https://...`) ko phone browser mein kholein (Android par Chrome, iPhone par Safari).
2. **Android (Chrome):** Menu (⋮) → **Install app** / **Add to Home screen**.
3. **iPhone (Safari):** Share button (□↑) → **Add to Home Screen**.
4. Microphone use karne ke liye HTTPS zaroori hai (ya local PC par `http://localhost:8000`).

---

## 9. Troubleshooting

- **Voice nahi chal rahi:** Check karein ke HTTPS ya `localhost` use ho raha hai aur browser ko microphone permission mili hai. Settings mein **Test** dabakar `GEMINI_TTS_API_KEY` aur `GEMINI_STT_API_KEY` verify karein.
- **Database locked / PostgreSQL error:** Production mein `DATABASE_URL` PostgreSQL connection string par set karein; local mein default `sqlite:///./ultron.db` automatic ban jata hai.
- **Auth screen aa rahi hai:** Agar aapne `.env` mein `ADMIN_PASSWORD` set kiya hai to wahi password login screen par dalein.
