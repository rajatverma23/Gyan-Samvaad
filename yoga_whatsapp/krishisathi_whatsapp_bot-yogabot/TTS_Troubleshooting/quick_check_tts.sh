#!/bin/bash

# Quick Check for English TTS - One Command
# Usage: bash quick_check_tts.sh

echo "🔍 Quick English TTS Check"
echo "================================"
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

ISSUES=0

# Check 1: WAV file
if [ -f "Mar_F_Eng_Day11_018.wav" ]; then
    SIZE=$(wc -c < Mar_F_Eng_Day11_018.wav)
    echo -e "${GREEN}✓${NC} Mar_F_Eng_Day11_018.wav exists (${SIZE} bytes)"
else
    echo -e "${RED}✗${NC} Mar_F_Eng_Day11_018.wav MISSING"
    ISSUES=$((ISSUES + 1))
fi

# Check 2: Base64 file
if [ -f "ref_audio_english_base64" ]; then
    SIZE=$(wc -c < ref_audio_english_base64)
    if [ $SIZE -gt 10000 ]; then
        echo -e "${GREEN}✓${NC} ref_audio_english_base64 exists (${SIZE} chars)"
    else
        echo -e "${YELLOW}⚠${NC} ref_audio_english_base64 too small (${SIZE} chars)"
        ISSUES=$((ISSUES + 1))
    fi
else
    echo -e "${RED}✗${NC} ref_audio_english_base64 MISSING"
    echo "   Run: python3 prepare_ref_audio.py"
    ISSUES=$((ISSUES + 1))
fi

# Check 3: Ngrok
echo -n "Testing ngrok endpoint... "
if curl -s -o /dev/null -w "%{http_code}" --max-time 5 https://800ed9a6a87b.ngrok-free.app/ 2>/dev/null | grep -q "200\|404"; then
    echo -e "${GREEN}✓${NC} Ngrok is UP"
else
    echo -e "${RED}✗${NC} Ngrok is DOWN or unreachable"
    echo "   Check: https://800ed9a6a87b.ngrok-free.app/"
    ISSUES=$((ISSUES + 1))
fi

# Check 4: Bot file
if [ -f "whatsapp_bot_updated.js" ]; then
    if grep -q "REF_AUDIO_ENGLISH_BASE64" whatsapp_bot_updated.js; then
        echo -e "${GREEN}✓${NC} Bot config has English TTS setup"
    else
        echo -e "${RED}✗${NC} Bot config missing English TTS setup"
        ISSUES=$((ISSUES + 1))
    fi
else
    echo -e "${RED}✗${NC} whatsapp_bot_updated.js MISSING"
    ISSUES=$((ISSUES + 1))
fi

echo ""
echo "================================"

if [ $ISSUES -eq 0 ]; then
    echo -e "${GREEN}✓ All checks passed!${NC}"
    echo ""
    echo "English TTS should work. If not:"
    echo "  1. Run full diagnostic: npm run debug-tts"
    echo "  2. Check bot logs for errors"
else
    echo -e "${RED}✗ Found $ISSUES issue(s)${NC}"
    echo ""
    echo "Quick fixes:"
    if [ ! -f "ref_audio_english_base64" ]; then
        echo "  → python3 prepare_ref_audio.py"
    fi
    echo ""
    echo "For detailed diagnosis:"
    echo "  → npm run debug-tts"
    echo "  → See TTS_TROUBLESHOOTING.md"
fi

echo ""
exit $ISSUES