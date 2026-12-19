DHARMU YOUTUBE LIVE BOT - RENDER BUILD
======================================

यह पैकेज Render Background Worker के लिए तैयार किया गया है। इसमें शामिल हैं:
- Telegram bot polling (कोई public web port जरूरी नहीं)
- FFmpeg और Telegram Local Bot API Server
- Telegram Local Bot API से 2,000 MB तक वीडियो download सीमा और unlimited download size
- 40 वीडियो तक playlist, आखिरी वीडियो के बाद playlist फिर से loop
- 720p / 30fps / H.264 / AAC में video normalization ताकि अलग-अलग resolution/audio वाले clips concat में न टूटें (vertical clips में side bars आएँगे)
- FFmpeg के अचानक बंद होने पर सीमित automatic retry
- Render persistent disk पर playlist, videos, Stream Key, thumbnail और metadata save

IMPORTANT: Render पर Background Worker और Persistent Disk paid resources हैं। Free web service को 24/7 streaming worker समझकर इस्तेमाल न करें।

1) GITHUB पर अपलोड
------------------
1. इस ZIP को extract करें।
2. पूरे folder के अंदर की files GitHub repository के root में upload करें।
3. Original ZIP या .env file public repository में upload न करें। इस Render package में .env और पुरानी Stream Key शामिल नहीं है।

2) TELEGRAM API ID / HASH
-------------------------
2 GB तक की video download के लिए Local Bot API Server इस्तेमाल होता है।
1. https://my.telegram.org खोलें और अपने Telegram account से login करें।
2. API development tools में application बनाकर api_id और api_hash लें।
3. इनको Render में TELEGRAM_API_ID और TELEGRAM_API_HASH के रूप में भरें।
   API_ID / API_HASH, BOT_TOKEN से अलग values हैं।

3) RENDER DEPLOY
---------------
1. Render Dashboard खोलें: https://dashboard.render.com/
2. New + > Blueprint चुनें।
3. GitHub repository connect करें जिसमें render.yaml है।
4. Blueprint review करें। यह Background Worker, Docker runtime और 5 GB persistent disk बनाएगा।
5. ये environment variables भरें:
   - BOT_TOKEN: BotFather से नया Telegram bot token
   - ADMIN_ID: आपका numeric Telegram user ID
   - TELEGRAM_API_ID: my.telegram.org वाला api_id
   - TELEGRAM_API_HASH: my.telegram.org वाला api_hash
6. Deploy Blueprint दबाएँ।
7. पहली बार boot पर 24 included videos को common 720p/30fps format में normalize किया जाएगा। इसमें कुछ समय लग सकता है।

4) TELEGRAM BOT START
---------------------
Deploy complete होने के बाद Telegram में bot खोलें:
1. /start
2. /setkey भेजें और नया YouTube Stream Key भेजें।
3. /playlist से included 24 videos check करें।
4. /startlive भेजें।
5. /stoplive से stream बंद करें।

Bot commands:
/start, /help, /setkey, /startlive, /stoplive, /playlist, /clearplaylist,
/status, /settitle, /setdescription, /settags, /metadata, /startpublic,
/starturl, /youtubehelp

5) YOUTUBE TITLE / DESCRIPTION / TAGS / THUMBNAIL
--------------------------------------------------
/settitle, /setdescription, /settags और Telegram photo upload metadata save करते हैं।
ये YouTube पर अपने-आप apply केवल /startpublic (YouTube Data API + OAuth) mode में होते हैं।
/startlive (manual Stream Key) mode में YouTube Studio पर title/description/thumbnail manually set करें।

/startpublic के लिए optional Google OAuth:
1. Google Cloud Console में YouTube Data API v3 enable करें।
2. OAuth Desktop client JSON बनाएं।
3. Local machine पर credentials.json रखकर setup_youtube_auth.py चलाएँ और youtube_token.json बनाएं।
4. Render में credentials.json को Secret File path /etc/secrets/credentials.json पर upload करें।
5. youtube_token.json को Secret File path /etc/secrets/youtube_token.json पर upload करें।
   Startup पर token persistent disk में copy होगा ताकि refresh token update save हो सके।
6. फिर /startpublic चलाएँ। Channel live eligibility, OAuth permissions और API quota जरूरी हैं।

6) IMPORTANT LIMITS / SECURITY
------------------------------
- Local Bot API Server Telegram के आधिकारिक Bot API server source पर आधारित है।
- इस package में LOCAL_BOT_API=1 है; Render startup API_ID/HASH check करेगा।
- पहली बार startup Telegram hosted Bot API से logOut करेगा और persistent disk पर marker रखेगा।
- Stream Key bot में /setkey से दोबारा set करें।
- ZIP में पुरानी .env और data/.stream_key जानबूझकर हटाई गई हैं। Production से पहले BotFather से नया BOT_TOKEN और YouTube से नया Stream Key बनाएं, खासकर अगर पुरानी ZIP कहीं public/share हुई थी।
- API_HASH, BOT_TOKEN, Stream Key, credentials.json और youtube_token.json किसी को न दें।
- 2,000 MB से बड़ी video इस bot द्वारा स्वीकार नहीं होगी। Disk खाली जगह भी check करें।
- 40 videos की playlist सीमा लागू है।
- Stream stability Render plan, CPU, internet, YouTube ingest और video validity पर निर्भर करती है। FFmpeg exits पर bot 10 consecutive short failures तक retry करता है; यह 100% uptime guarantee नहीं है।
- Render disk /var/data पर mount है। Disk के बाहर runtime changes redeploy पर खो सकते हैं।

LOCAL TESTING
-------------
Local environment में pip install -r requirements.txt और FFmpeg install करें।
.env.example को .env बनाकर values भरें। Local Bot API Server न चल रहा हो तो LOCAL_BOT_API=0 रखें (20 MB Telegram hosted API limit)।
