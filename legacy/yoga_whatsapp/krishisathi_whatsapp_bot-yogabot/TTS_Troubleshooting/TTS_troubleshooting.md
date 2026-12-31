# English TTS Not Working - Quick Troubleshooting Guide

## 🔍 Run Diagnostic Script

```bash
python3 debug_english_tts.py
```

This will check:
- ✓ Reference audio file exists
- ✓ Base64 file exists and is valid
- ✓ Ngrok endpoint is reachable
- ✓ TTS API responds correctly
- ✓ Bot configuration is correct

---

## 🚨 Common Issues & Fixes

### Issue 1: Missing Reference Audio File

**Symptom:**
```
❌ Reference audio file NOT found: Mar_F_Eng_Day11_018.wav
```

**Fix:**
```bash
# Ensure Mar_F_Eng_Day11_018.wav is in your project directory
ls -lh Mar_F_Eng_Day11_018.wav
```

---

### Issue 2: Missing Base64 File

**Symptom:**
```
❌ Base64 file NOT found: ref_audio_english_base64
```

**Fix:**
```bash
# Generate base64 files
python3 prepare_ref_audio.py

# Verify creation
ls -lh ref_audio_english_base64
cat ref_audio_english_base64 | wc -c  # Should be > 10000 chars
```

---

### Issue 3: Ngrok Endpoint Down

**Symptom:**
```
❌ Could not connect to ngrok endpoint
```

**Fixes:**

**A) Check if ngrok is running:**
```bash
curl -I https://800ed9a6a87b.ngrok-free.app/v1/tts
```

**B) If ngrok URL changed, update in bot:**
```javascript
// In whatsapp_bot_updated.js, find and update:
'eng': {
    ttsEndpoint: 'https://NEW_NGROK_URL.ngrok-free.app/v1/tts',  // ← Update here
    // ...
}
```

**C) Restart ngrok and update URL**

---

### Issue 4: Bot Not Loading Base64 File

**Symptom:**
```
Error: ENOENT: no such file or directory, open './ref_audio_english_base64'
```

**Fix:**
```bash
# Check bot is in same directory as base64 files
pwd
ls -la ref_audio_english_base64

# Verify file has content
wc -c ref_audio_english_base64
```

---

### Issue 5: Text Preprocessing Removing Everything

**Symptom:**
TTS is skipped with: `⚠️ Skipping audio response - no content after preprocessing`

**Test:**
```bash
# Test preprocessing
node test_preprocessing.js "This is a test message"

# Should output cleaned text, not empty string
```

**Fix:**
If text is being over-cleaned, modify `preprocessTextForTTS()` function.

---

### Issue 6: TTS API Error

**Symptom:**
```
❌ TTS API returned error status: 500
```

**Debug:**

**A) Test API manually:**
```bash
# Create test script
cat > test_tts_manual.py << 'EOF'
import requests
import base64

with open('Mar_F_Eng_Day11_018.wav', 'rb') as f:
    ref_audio = base64.b64encode(f.read()).decode('utf-8')

payload = {
    "ref_audio_base64": ref_audio,
    "ref_text": "This needs to be according to International agreements.",
    "gen_text": "Hello world"
}

response = requests.post(
    "https://800ed9a6a87b.ngrok-free.app/v1/tts",
    params={"lang": "en"},
    json=payload,
    timeout=60
)

print(f"Status: {response.status_code}")
print(f"Response: {response.text[:200]}")
EOF

python3 test_tts_manual.py
```

**B) Check TTS server logs**

---

## 🧪 Manual Testing Steps

### Step 1: Verify Files Exist
```bash
# Check all required files
ls -lh Mar_F_Eng_Day11_018.wav
ls -lh ref_audio_english_base64
ls -lh whatsapp_bot_updated.js
```

### Step 2: Test Base64 Generation
```bash
python3 prepare_ref_audio.py

# Should output:
# ✅ Successfully created ref_audio_english_base64
```

### Step 3: Test Ngrok Connectivity
```bash
curl -v https://800ed9a6a87b.ngrok-free.app/v1/tts

# Should NOT get connection refused
```

### Step 4: Test TTS API Directly
```bash
# Run the debug script
python3 debug_english_tts.py

# Look for: ✓ TTS API (minimal)
```

### Step 5: Check Bot Logs
```bash
# Start bot and watch logs
npm start

# Look for TTS-related errors
# Should see: "📞 TTS Request for eng:"
```

---

## 📋 Complete Diagnostic Checklist

Run each command and note results:

```bash
# 1. Files exist?
[ ] ls -lh Mar_F_Eng_Day11_018.wav
[ ] ls -lh ref_audio_english_base64

# 2. Base64 valid?
[ ] python3 -c "import base64; open('ref_audio_english_base64').read(); print('OK')"

# 3. Ngrok reachable?
[ ] curl -I https://800ed9a6a87b.ngrok-free.app/

# 4. TTS API works?
[ ] python3 debug_english_tts.py

# 5. Bot config correct?
[ ] grep -n "REF_AUDIO_ENGLISH_BASE64" whatsapp_bot_updated.js

# 6. Preprocessing works?
[ ] node test_preprocessing.js "Hello world"
```

---

## 🔧 Expected Output When Working

### Bot Startup:
```
✅ WhatsApp Client is ready!
```

### When TTS is called:
```
📞 TTS Request for eng: https://800ed9a6a87b.ngrok-free.app/v1/tts
  Original text length: 50 chars
  Cleaned text length: 45 chars
  URL: https://800ed9a6a87b.ngrok-free.app/v1/tts?lang=en
  Ref text: This needs to be according to...
  Gen text (cleaned): Hello world...
✅ TTS audio generated: ./audio/output_1234567890.wav (150.23 KB)
```

---

## 🆘 If Still Not Working

1. **Run full diagnostic:**
   ```bash
   python3 debug_english_tts.py > debug_output.txt 2>&1
   ```

2. **Share the output** with details about which step fails

3. **Check these specific things:**
   - [ ] Is `Mar_F_Eng_Day11_018.wav` in the correct directory?
   - [ ] Is `ref_audio_english_base64` non-empty?
   - [ ] Can you curl the ngrok endpoint?
   - [ ] Are there any firewall issues?
   - [ ] Is the bot actually trying to call TTS? (check logs)

---

## 📞 Quick Test Commands

### Test 1: File exists and has content
```bash
test -f Mar_F_Eng_Day11_018.wav && echo "✓ WAV exists" || echo "✗ WAV missing"
test -f ref_audio_english_base64 && echo "✓ Base64 exists" || echo "✗ Base64 missing"
test -s ref_audio_english_base64 && echo "✓ Base64 has content" || echo "✗ Base64 empty"
```

### Test 2: Ngrok is up
```bash
curl -s -o /dev/null -w "%{http_code}" https://800ed9a6a87b.ngrok-free.app/ | grep -q "200\|404" && echo "✓ Ngrok up" || echo "✗ Ngrok down"
```

### Test 3: TTS responds
```bash
python3 debug_english_tts.py | grep "TTS API (minimal)" | grep "✓" && echo "✓ TTS works" || echo "✗ TTS broken"
```

---

## 💡 Most Common Solution

**90% of the time, the issue is:**

1. **Missing base64 file** → Run: `python3 prepare_ref_audio.py`
2. **Ngrok URL changed** → Update URL in `whatsapp_bot_updated.js`
3. **Wrong directory** → Ensure all files in same directory as bot

**Quick fix:**
```bash
# Regenerate everything
python3 prepare_ref_audio.py
python3 debug_english_tts.py
```

If diagnostic passes but bot still fails, the issue is in bot code logic, not TTS setup.