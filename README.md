# tibber-pulse-watchdog
Small script to check Tibber Pulse status and alert via Telegram if something is wrong

Requirements: 
1. Computer with Python installed (e.g. Raspberry Pi)
2. Tibber API (get it via https://developer.tibber.com/settings/access-token)
3. Telegram Bot Token & own Telegram ID (setup see see below)

Setup of Telegram Bot:

In Telegram, message @BotFather → /newbot → give it a name → you’ll receive a bot token (format: 123456:ABC-DEF...).
Type /start once to your new bot (otherwise it won’t be able to send you anything).
Get your chat ID: message the @userinfobot bot, which will show you your numeric ID. (Alternatively, go to https://api.telegram.org/bot<TOKEN>/getUpdates and copy the chat.id.)

You now have BOT_TOKEN and CHAT_ID – that’s all the script needs.

Create a directory /bin to your home directory and place the file tibber_pulse_watchdog.py in it.

Add a cron job with the following format:

*/10 * * * * TIBBER_TOKEN=xxx TELEGRAM_BOT_TOKEN=yyy TELEGRAM_CHAT_ID=zzz /usr/bin/python3 /home/YOURHOMEDIRECTORY/bin/tibber_pulse_watchdog.py >> /home/YOURHOMEDIRECTORY/tibber_watchdog.log 2>&1

Replace xxx by your Tibber API Token, yyy by your Telegram Bot Token and zzz by your Telegram account numeric user id. Adopt the path to your home directory.

How it works in a nutshell: It fetches the latest hourly consumption value via GraphQL, checks how old it is, and triggers an alert if it is older than SCHWELLE_MINUTEN (default 60). When the data is available again, an all-clear is sent. A hidden flag file ensures that, in the event of a prolonged outage, you only receive one notification, rather than one every 10 minutes.
A note on the Cloud API: Tibber provides hourly consumption data with a delay – hence the 60-minute threshold as a robust default. If you want to be alerted more quickly, using liveMeasurement (WebSocket) would be the alternative, but it is more complex and only makes sense if your contract enables live data. For “the Pulse has failed”, the hourly check is practically sufficient.
If you want to test the threshold, briefly set SCHWELLE_MINUTEN to a very small value – the alarm will then trigger immediately and you’ll see whether the Telegram message arrives on your phone.
