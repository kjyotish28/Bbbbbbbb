import telebot
import json
import os
from telebot import types

# --- CONFIGURATION ---
TOKEN = '8605579853:AAGQMIxX30j93GPpH7RnDlBrGvU_ieur7wA'
ADMIN_ID = "7004552573"  # Apni ID daal
QR_LINK = "https://files.catbox.moe/ekv1ya.jpg"
bot = telebot.TeleBot(TOKEN)

# --- DATABASE SETUP ---
DB_FILE = 'glory_db.json'

def load_data():
    if not os.path.exists(DB_FILE):
        return {
            "users": {}, 
            "stock": {"1basic": [], "2basic": [], "5basic": []},
            "history": [],
            "pending_payments": {}
        }
    with open(DB_FILE, 'r') as f:
        return json.load(f)

def save_data(data):
    with open(DB_FILE, 'w') as f:
        json.dump(data, f, indent=4)

# --- KEYBOARDS ---
def main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add("🛒 SHOP", "💰 ADD FUNDS")
    markup.add("📜 MY HISTORY", "📞 ADMIN CONTACT")
    return markup

# --- START COMMAND (WITH REFERRAL) ---
@bot.message_handler(commands=['start'])
def start(message):
    data = load_data()
    user_id = str(message.from_user.id)
    uname = message.from_user.first_name
    
    # New User logic for Referral
    is_new = False
    if user_id not in data["users"]:
        is_new = True
        data["users"][user_id] = {
            "name": uname, "balance": 0.0, "ref_by": None, "refs": 0, "history": []
        }
        
        # Check if joined via refer link
        args = message.text.split()
        if len(args) > 1:
            inviter_id = args[1]
            if inviter_id in data["users"] and inviter_id != user_id:
                data["users"][inviter_id]["balance"] += 1.0 # ₹1 per refer
                data["users"][inviter_id]["refs"] += 1
                data["users"][user_id]["ref_by"] = inviter_id
                bot.send_message(inviter_id, f"🎊 New Referral! ₹1 added to your wallet.")

    save_data(data)
    
    ref_link = f"https://t.me/{(bot.get_me()).username}?start={user_id}"
    
    welcome_text = (
        f"🔱 **GLORY BOT CREDIT** 🔱\n\n"
        f"👋 Welcome, {uname}!\n\n"
        f"💵 **Wallet Balance:** ₹{data['users'][user_id]['balance']}\n"
    )
    
    # Referral link sirf naye user ko dikhega (ya requirement ke hisab se condition toggle kar sakte ho)
    if is_new:
        welcome_text += f"🔗 **Referral Link:** {ref_link}\n💡 Earn ₹1 for every friend who joins!"

    bot.send_message(message.chat.id, welcome_text, reply_markup=main_menu())

# --- SHOP & LIVE STOCK ---
@bot.message_handler(func=lambda m: m.text == "🛒 SHOP")
def shop(message):
    data = load_data()
    text = "📦 **Live Stock Status:**\n\n"
    markup = types.InlineKeyboardMarkup()
    
    for pack in ["1basic", "2basic", "5basic"]:
        count = len(data["stock"][pack])
        text += f"🔹 {pack}: {count} keys available\n"
        # Stock khatam hone par payment button nahi dikhega
        if count > 0:
            markup.add(types.InlineKeyboardButton(f"Buy {pack}", callback_data=f"buy_{pack}"))
    
    bot.send_message(message.chat.id, text, reply_markup=markup)

# --- ADD FUNDS (QR + ADMIN APPROVAL) ---
@bot.message_handler(func=lambda m: m.text == "💰 ADD FUNDS")
def add_funds(message):
    bot.send_photo(message.chat.id, QR_LINK, caption="📸 Scan QR and pay.\n\nAfter payment, send your **Transaction ID** or **Screenshot** here for Admin Approval.")
    bot.register_next_step_handler(message, request_admin_approval)

def request_admin_approval(message):
    user_id = message.from_user.id
    # Admin ko approval request bhejna
    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("✅ Approve", callback_data=f"app_{user_id}"),
        types.InlineKeyboardButton("❌ Reject", callback_data=f"rej_{user_id}")
    )
    bot.send_message(ADMIN_ID, f"🔔 **New Payment Request**\nUser: {user_id}\nContent: {message.text}", reply_markup=markup)
    bot.reply_to(message, "⏳ Request sent to Admin. Wait for approval.")

# --- ADMIN COMMANDS: ADD STOCK & BROADCAST ---
@bot.message_handler(commands=['add'])
def admin_add_stock(message):
    if message.from_user.id == ADMIN_ID:
        try:
            # /add 1basic KEY-123
            _, pack, key = message.text.split()
            data = load_data()
            if pack in data["stock"]:
                data["stock"][pack].append(key)
                save_data(data)
                bot.reply_to(message, f"✅ Key added to {pack}!")
        except:
            bot.reply_to(message, "Usage: `/add 1basic KEY-123`")

@bot.message_handler(commands=['broadcast'])
def broadcast(message):
    if message.from_user.id == ADMIN_ID:
        msg_text = message.text.replace('/broadcast ', '')
        data = load_data()
        for user in data["users"]:
            try: bot.send_message(user, f"📢 **Announcement:**\n\n{msg_text}")
            except: pass

# --- CALLBACK HANDLERS (APPROVAL/BUY) ---
@bot.callback_query_handler(func=lambda call: True)
def callback_query(call):
    data = load_data()
    uid = str(call.from_user.id)
    
    if call.data.startswith("app_"): # Admin Approve
        target_id = call.data.split("_")[1]
        # Yahan amount add karne ka logic (manually or via input)
        bot.send_message(target_id, "✅ Your payment has been approved! Funds added.")
        bot.answer_callback_query(call.id, "Approved!")

    elif call.data.startswith("buy_"):
        pack = call.data.split("_")[1]
        # Stock check extra safety
        if len(data["stock"][pack]) > 0:
            # Payment logic (Wallet check)
            # Yahan balance deduct karne aur key deliver karne ka code aayega
            pass

# --- HISTORY ---
@bot.message_handler(func=lambda m: m.text == "📜 MY HISTORY")
def show_history(message):
    user_id = str(message.from_user.id)
    data = load_data()
    # Pura history ek message mein
    hist = data["users"].get(user_id, {}).get("history", ["No records found."])
    bot.send_message(message.chat.id, f"📋 **Your Activity History:**\n\n" + "\n".join(hist))

bot.polling()
