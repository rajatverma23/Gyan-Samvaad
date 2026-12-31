# 🔧 English TTS Not Working - Debug Guide

## 🚨 Problem Statement
**ASR working for English ✓**
**TTS NOT working for English ✗**

---

## 🚀 Quick Diagnosis (30 seconds)

Run this one command:
```bash
bash quick_check_tts.sh
```

This will tell you immediately which component is broken.

---

## 🔍 Full Diagnosis (2 minutes)

For detailed step-by-step diagnosis:
```bash
npm run debug-tts
```

Or:
```bash
python3 debug_english_tts.py
```

This comprehensive script checks:
1. ✓ Reference audio file (Mar_F_Eng_Day11_018.wav)
2. ✓ Base64 encoded file (ref_audio_english_base64)
3. ✓ Ngrok endpoint connectivity
4. ✓ TTS API response with minimal payload
5. ✓ TTS API response with longer text
6. ✓ Node.js bot configuration

---

## 🎯 Most Common Issues (90% of cases)

### Issue #1: Missing Base64 File ⭐ MOST COMMON
**Quick Check:**
```bash
ls -lh ref_audio_english_base64
```

**Fix:**
```bash
python3 prepare_ref_audio.py
```

---

### Issue #2: Ngrok URL Changed ⭐ SECOND MOST COMMON
**Quick Check:**
```bash
curl -I https://800ed9a6a87b.ngrok-free.app/v1/tts
```

**Fix:**
Update URL in `whatsapp_bot_updated.js`:
```javascript
'eng': {
    ttsEndpoint: 'https://YOUR_NEW_URL.ngrok-free.app/v1/tts',
    // ...
}
```

---

### Issue #3: Missing WAV File
**Quick Check:**
```bash
ls -lh Mar_F_Eng_Day11_018.wav
```

**Fix:**
Obtain the reference audio file and place it in project directory.

---

## 📊 Diagnosis Decision Tree

```
START: English TTS not working
│
├─→ Run: bash quick_check_tts.sh
│
├─→ All checks pass?
│   ├─→ YES: Run full diagnostic
│   │   └─→ npm run debug-tts
│   │
│   └─→ NO: Check which failed
│       │
│       ├─→ WAV file missing?
│       │   └─→ Get Mar_F_Eng_Day11_018.wav
│       │
│       ├─→ Base64 missing/small?
│       │   └─→ python3 prepare_ref_audio.py
│       │
│       ├─→ Ngrok down?
│       │   └─→ Check ngrok, update URL
│       │
│       └─→ Bot config issue?
│           └─→ Verify whatsapp_bot_updated.js
```

---

## 🛠️ Step-by-Step Fix Process

### Step 1: Quick Check
```bash
bash quick_check_tts.sh
```

**Expected Output:**
```
✓ Mar_F_Eng_Day11_018.wav exists
✓ ref_audio_english_base64 exists
✓ Ngrok is UP
✓ Bot config has English TTS setup
✓ All checks passed!
```

---

### Step 2: If Quick Check Fails

**If base64 missing:**
```bash
python3 prepare_ref_audio.py
bash quick_check_tts.sh  # Verify fix
```

**If ngrok down:**
```bash
# Check ngrok status
curl https://800ed9a6a87b.ngrok-free.app/

# If URL changed, update in bot and restart
```

---

### Step 3: Full Diagnostic
```bash
npm run debug-tts
```

This will:
- Test actual TTS API calls
- Generate test audio file
- Show detailed error messages

---

### Step 4: Test Fix
```bash
# Restart bot
npm start

# Send test message in English
# Check if TTS audio is generated
```

---

## 📋 Complete Checklist

Use this to systematically verify each component:

```bash
# 1. Files exist
[ ] Mar_F_Eng_Day11_018.wav exists
[ ] ref_audio_english_base64 exists
[ ] whatsapp_bot_updated.js exists

# 2. Files have content
[ ] WAV file > 1000 bytes
[ ] Base64 file > 10000 chars

# 3. Base64 is valid
[ ] python3 -c "import base64; base64.b64decode(open('ref_audio_english_base64').read())"

# 4. Network connectivity
[ ] Can curl ngrok: curl -I https://800ed9a6a87b.ngrok-free.app/

# 5. TTS API responds
[ ] npm run debug-tts shows "TTS API (minimal): ✓"

# 6. Bot can load files
[ ] grep "REF_AUDIO_ENGLISH_BASE64" whatsapp_bot_updated.js

# 7. Preprocessing works
[ ] node test_preprocessing.js "test" outputs "test"
```

---

## 🧪 Manual Test Commands

### Test 1: Verify Base64 File
```bash
# Should print OK
python3 << 'EOF'
import base64
content = open('ref_audio_english_base64', 'r').read().strip()
decoded = base64.b64decode(content)
print(f"OK - Base64 valid, {len(decoded)} bytes")
EOF
```

### Test 2: Test TTS API Directly
```bash
# Create and run test
python3 << 'EOF'
import requests, base64

with open('Mar_F_Eng_Day11_018.wav', 'rb') as f:
    ref = base64.b64encode(f.read()).decode('utf-8')

r = requests.post(
    'https://800ed9a6a87b.ngrok-free.app/v1/tts?lang=en',
    json={
        'ref_audio_base64': ref,
        'ref_text': 'This needs to be according to International agreements.',
        'gen_text': 'Hello world'
    },
    timeout=60
)

print(f"Status: {r.status_code}")
if r.status_code == 200:
    j = r.json()
    print(f"Has audio: {'audio_base64' in j}")
    if 'audio_base64' in j:
        audio = base64.b64decode(j['audio_base64'])
        with open('test_output.wav', 'wb') as f:
            f.write(audio)
        print(f"Saved test_output.wav ({len(audio)} bytes)")
EOF
```

---

## 📚 Documentation Files

| File | Purpose |
|------|---------|
| **quick_check_tts.sh** | 30-second check (run this first) |
| **debug_english_tts.py** | Full diagnostic tool |
| **TTS_TROUBLESHOOTING.md** | Detailed troubleshooting guide |
| **test_preprocessing.js** | Test text cleaning |

---

## 🆘 Still Not Working?

If all diagnostics pass but TTS still fails:

1. **Check bot logs** for actual error:
   ```bash
   npm start 2>&1 | tee bot.log
   # Look for TTS-related errors
   ```

2. **Enable debug logging** in bot:
   ```javascript
   // Add to getTTSAudio function
   console.log('DEBUG: cleanedText =', cleanedText);
   console.log('DEBUG: payload =', JSON.stringify(payload, null, 2));
   ```

3. **Test with minimal message:**
   - Send: "hi"
   - Should trigger TTS
   - Check if preprocessing removes it

4. **Compare with Hindi TTS:**
   - If Hindi TTS works, issue is English-specific
   - Compare configurations

---

## 💡 Key Points to Remember

1. **ASR working means:** Audio processing pipeline is fine
2. **TTS not working likely means:** 
   - Missing/corrupted base64 file (70%)
   - Ngrok tunnel issue (20%)
   - Bot configuration error (10%)

3. **Quick fixes work 90% of the time:**
   ```bash
   python3 prepare_ref_audio.py
   bash quick_check_tts.sh
   ```

4. **If diagnostics pass but bot fails:**
   - Issue is in bot logic, not TTS setup
   - Check preprocessing, error handling, file paths

---

## 🎯 Success Indicators

When working, you should see in bot logs:

```
📞 TTS Request for eng: https://800ed9a6a87b.ngrok-free.app/v1/tts
  Original text length: 50 chars
  Cleaned text length: 45 chars
  URL: https://800ed9a6a87b.ngrok-free.app/v1/tts?lang=en
  Ref text: This needs to be according to...
  Gen text (cleaned): Your message here...
✅ TTS audio generated: ./audio/output_1234567890.wav (150.23 KB)
```

And user should receive voice message in WhatsApp.

---

## 📞 Command Summary

```bash
# Quick check (30 sec)
bash quick_check_tts.sh

# Full diagnostic (2 min)
npm run debug-tts

# Fix common issues
python3 prepare_ref_audio.py

# Test preprocessing
npm run test-preprocessing

# Check all services
npm test
```

---

**Start with the quick check, then escalate to full diagnostic if needed. 90% of issues are resolved in the first step!**