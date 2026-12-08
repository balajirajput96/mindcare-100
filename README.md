# MindCare ₹100 — Online Psychologist & Therapist App (Python + FastAPI + Kivy/Buildozer)

एक पूरा Python आधारित ऑनलाइन **Psychologist & Therapist** प्लेटफ़ॉर्म जहाँ कोई भी साइकोलॉजिस्ट और थेरेपिस्ट लॉग इन करके अपना अकाउंट बना सकता है, और हर सेशन का प्राइस प्लेटफ़ॉर्म स्तर पर **₹100** फिक्स सेट रहता है।

## मुख्य फ़ीचर्स (Key Features)

1. **Psychologist / Therapist अकाउंट व डैशबोर्ड**:
   - साइनअप करते ही अपना खुद का थेरेपिस्ट अकाउंट व पब्लिक प्रोफ़ाइल तैयार।
   - फिक्स **₹100 / सेशन** प्राइस लॉक (बैकएंड व डेटाबेस दोनों स्तर पर सुरक्षित)।
   - प्रोफ़ाइल, क्वालिफिकेशन, स्पेशलाइज़ेशन, भाषाएं, टाइम स्लॉट्स, और Online/Offline स्टेटस मैनेज करने की सुविधा।
   - कुल पेड सेशन, अपकमिंग सेशन और कुल कमाई (`₹100 × paid sessions`) का डैशबोर्ड।
2. **ऑनलाइन क्लाइंट बुकिंग व ₹100 पेमेंट**:
   - कोई भी ऑनलाइन वेब ऐप या Android ऐप खोलकर थेरेपिस्ट खोज सकता है और ₹100 में सेशन बुक कर सकता है।
   - डबल-बुकिंग से बचाव (SQLite unique slot index)।
   - **Demo ₹100 Instant Payment** (तुरंत टेस्ट करने के लिए) + **Razorpay Orders & HMAC Verification** (असली UPI/Card पेमेंट के लिए तैयार)।
3. **ऑनलाइन चैट और वीडियो सेशन रूम**:
   - ₹100 पेमेंट कन्फर्म होते ही प्राइवेट इन-ऐप चैट और ऑनलाइन वीडियो कॉल लिंक अनलॉक।
4. **दोनों फॉर्मेट में तैयार**:
   - **Python FastAPI Web App + REST API** (`backend/`): ब्राउज़र से सीधे इस्तेमाल करने के लिए।
   - **Python Kivy + Buildozer Android App** (`mobile_app/`): Google Play Store के लिए `.aab` बिल्ड करने हेतु।

---

## प्रोजेक्ट स्ट्रक्चर

- `backend/app/` — FastAPI सर्वर, SQLite डेटाबेस, PBKDF2 + JWT Auth, ₹100 पेमेंट और API रूट्स
- `backend/templates/` — हिंदी/अंग्रेज़ी रिस्पॉन्सिव वेब ऐप, पेमेंट चेकआउट (`/pay/{id}`), और Play Store Privacy Policy (`/privacy-policy`)
- `mobile_app/` — Kivy Android मोबाइल ऐप (`main.py`, `api_client.py`, `screens/`, `buildozer.spec`)
- `tests/` — एंड-टू-एंड ऑटोमेटेड यूनिट और API टेस्ट्स
- `docs/PLAY_STORE_GUIDE.md` — लाइव होस्टिंग, `.aab` बिल्ड, Keystore साइनिंग और Play Store सबमिशन गाइड

---

## लोकल कंप्यूटर पर चलाने का तरीका (Quick Start)

### 1. Python Backend + Web App चलाएं
```bash
cd mindcare-100
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```
अब ब्राउज़र में खोलें:
- Web App: http://127.0.0.1:8000/
- API Docs: http://127.0.0.1:8000/docs
- Privacy Policy: http://127.0.0.1:8000/privacy-policy

### 2. Kivy Mobile App डेस्कटॉप पर टेस्ट करें (यदि Kivy इंस्टॉल है)
```bash
pip install -r mobile_app/requirements.txt
MINDCARE_API_URL=http://127.0.0.1:8000 python3 mobile_app/main.py
```

### 3. ऑटोमेटेड टेस्ट्स चलाएं
```bash
pip install -r backend/requirements.txt -r tests/requirements.txt
python3 -m unittest discover -s tests -v
```

### 4. Play Store पर डालने के लिए
पूरी प्रक्रिया [docs/PLAY_STORE_GUIDE.md](docs/PLAY_STORE_GUIDE.md) में देखें।
