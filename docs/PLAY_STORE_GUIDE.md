# Google Play Store Publishing Guide — MindCare ₹100

यह गाइड आपको अपने Python + Kivy Android ऐप को साइन किए हुए `.aab` (Android App Bundle) में बदलकर **Google Play Console** पर अपलोड करने के पूरे स्टेप्स बताती है।

---

## Step 1: पहले Python Backend को Live Online Server पर Deploy करें

मोबाइल ऐप को ऑनलाइन चलाने के लिए बैकएंड (`backend/`) को पब्लिक HTTPS URL पर डिप्लॉय करना जरूरी है:

1. इस प्रोजेक्ट को अपने GitHub रिपॉजिटरी में पुश करें।
2. **Render** / **Railway** / **Fly.io** / **VPS** पर `Dockerfile` या `render.yaml` से डिप्लॉय करें।
3. Production Environment Variables सेट करें:
   - `MINDCARE_ENV=production`
   - `MINDCARE_SECRET_KEY=<लंबा रैंडम सीक्रेट की>`
   - असली ₹100 UPI/Card पेमेंट के लिए:
     - `MINDCARE_PAYMENT_MODE=razorpay`
     - `RAZORPAY_KEY_ID=<your_live_or_test_key_id>`
     - `RAZORPAY_KEY_SECRET=<your_live_or_test_key_secret>`
   - ध्यान दें: Render के Free plan पर `/tmp/mindcare100.db` रीस्टार्ट होने पर रीसेट हो सकता है; प्रोडक्शन के लिए Persistent Disk (`/data/mindcare100.db`) या Managed DB इस्तेमाल करें।
4. डिप्लॉय होने के बाद आपका लाइव URL मिलेगा (उदा. `https://mindcare100.onrender.com`)।
5. `mobile_app/config.py` में `DEFAULT_API_BASE_URL` को अपने लाइव HTTPS URL पर अपडेट करें।

---

## Step 2: Android `.aab` (App Bundle) Build करें (Linux / GitHub Actions)

### Option A: GitHub Actions से ऑटोमैटिक बिल्ड
1. GitHub पर अपने रिपॉजिटरी के **Actions** टैब में जाएं।
2. **CI Tests & Android Build** -> **Run workflow** चुनें और `build_android = true` सेट करके चलाएं।
3. बिल्ड पूरा होने पर `mindcare100-android-aab` आर्टिफैक्ट डाउनलोड करें।

### Option B: अपने Ubuntu Linux कंप्यूटर पर लोकल बिल्ड
```bash
sudo apt-get update
sudo apt-get install -y git zip unzip openjdk-17-jdk autoconf libtool pkg-config zlib1g-dev libncurses5-dev cmake libffi-dev libssl-dev
pip install buildozer cython==0.29.36
cd mobile_app
buildozer android release
```
तैयार फाइल `mobile_app/bin/mindcare100-1.0.0-arm64-v8a_armeabi-v7a-release.aab` में मिलेगी।

---

## Step 3: `.aab` को Release Keystore से Sign करें

Play Store केवल Signed `.aab` स्वीकार करता है:

```bash
keytool -genkey -v -keystore mindcare100-release.keystore \
  -alias mindcare100 -keyalg RSA -keysize 2048 -validity 10000

jarsigner -verbose -sigalg SHA256withRSA -digestalg SHA-256 \
  -keystore mindcare100-release.keystore \
  mobile_app/bin/<your-file>-release.aab mindcare100
```
*(Keystore फाइल और पासवर्ड को सुरक्षित रखें — इसे कभी GitHub पर कमिट न करें।)*

---

## Step 4: Google Play Console पर अपलोड और सबमिट करें

1. **Google Play Developer Account** (`$25` एक बार की फीस व ID verification) में लॉग इन करें: https://play.google.com/console
2. **Create App** चुनें (App Name: `MindCare 100`, Type: `App`, Free/Paid चुनें)।
3. अनिवार्य **App Content Declarations** भरें:
   - **Privacy Policy URL**: `https://<your-live-domain>/privacy-policy` (बैकएंड में पहले से बना है!)
   - **Health / Mental Health Declaration**: बताएं कि यह ऐप लाइसेंस्ड/रजिस्टर्ड काउंसलिंग व साइकोलॉजी सेशन बुकिंग प्लेटफ़ॉर्म है और इमरजेंसी मेडिकल सर्विस नहीं है।
   - **Data Safety**: Account info (Name, Email, Optional Phone) और Encrypted in transit (HTTPS) डिक्लेयर करें।
   - **Content Rating & Target Audience**: 18+ या उचित आयु वर्ग चुनें।
4. **Store Listing Assets** अपलोड करें:
   - App Icon (512x512 PNG)
   - Feature Graphic (1024x500 PNG)
   - कम से कम 2–4 Phone Screenshots
5. **Closed Testing / Production Track**:
   - यदि आपका नया Personal Play Developer Account है, तो Google नीति के अनुसार 14 दिन की Closed Testing (कम से कम 12 testers) पूरी करनी होगी, जिसके बाद **Production** रिलीज़ लाइव होगा।
