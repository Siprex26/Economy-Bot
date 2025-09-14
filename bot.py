import discord
from discord.ext import commands
import json
import os

# ---------- CONFIGURACIÓN ----------
intents = discord.Intents.default()
intents.members = True
intents.message_content = True
bot = commands.Bot(command_prefix="$", intents=intents)

CURRENCY = "<:ryo:1409071284716830740>"
DATA_FILE = "economy.json"
SHOP_FILE = "shop.json"
CONFIG_FILE = "config.json"

# ---------- FUNCIONES DE GUARDADO Y CARGA ----------
def load_json(file):
    if not os.path.exists(file):
        with open(file, "w") as f:
            json.dump({}, f)
    with open(file, "r") as f:
        return json.load(f)

def save_json(file, data):
    with open(file, "w") as f:
        json.dump(data, f, indent=4)

def get_balance(user_id):
    data = load_json(DATA_FILE)
    if str(user_id) not in data:
        data[str(user_id)] = {"wallet": 0, "bank": 0, "inventory": []}
        save_json(DATA_FILE, data)
    return data[str(user_id)]

def set_balance(user_id, wallet=None, bank=None):
    data = load_json(DATA_FILE)
    if str(user_id) not in data:
        data[str(user_id)] = {"wallet": 0, "bank": 0, "inventory": []}
    if wallet is not None:
        data[str(user_id)]["wallet"] = wallet
    if bank is not None:
        data[str(user_id)]["bank"] = bank
    save_json(DATA_FILE, data)

# ---------- COMANDOS DE USUARIO ----------
@bot.command()
async def bal(ctx, member: discord.Member = None):
    """Muestra el balance"""
    member = member or ctx.author
    bal = get_balance(member.id)
    embed = discord.Embed(
        title=f"Balance de {member.display_name}",
        description=f"💰 Billetera: {bal['wallet']} {CURRENCY}\n🏦 Banco: {bal['bank']} {CURRENCY}",
        color=discord.Color.green()
    )
    await ctx.send(embed=embed)

@bot.command()
async def pay(ctx, member: discord.Member, amount: int):
    """Pagar a otro usuario desde la billetera"""
    if amount <= 0:
        return await ctx.send("❌ Ingresa un monto válido.")
    sender = get_balance(ctx.author.id)
    receiver = get_balance(member.id)
    if sender["wallet"] < amount:
        return await ctx.send("❌ No tienes suficiente dinero en tu billetera.")
    
    set_balance(ctx.author.id, wallet=sender["wallet"] - amount)
    set_balance(member.id, wallet=receiver["wallet"] + amount)
    await ctx.send(f"✅ {ctx.author.mention} pagó {amount} {CURRENCY} a {member.mention}")

@bot.command()
async def give_money(ctx, member: discord.Member, amount: int):
    """Dar dinero como admin"""
    if not ctx.author.guild_permissions.administrator:
        return await ctx.send("❌ No tienes permisos.")
    receiver = get_balance(member.id)
    set_balance(member.id, wallet=receiver["wallet"] + amount)
    await ctx.send(f"✅ Se dieron {amount} {CURRENCY} a {member.mention}")

# ---------- COMANDOS DE ADMIN ----------
@bot.command()
async def set_bal(ctx, member: discord.Member, amount: int, tipo: str):
    """Setea el dinero de alguien en Wallet o Bank"""
    if not ctx.author.guild_permissions.administrator:
        return await ctx.send("❌ No tienes permisos.")
    
    bal = get_balance(member.id)
    if tipo.lower() in ["wallet", "billetera"]:
        set_balance(member.id, wallet=amount)
        msg = "billetera"
    elif tipo.lower() in ["bank", "banco"]:
        set_balance(member.id, bank=amount)
        msg = "banco"
    else:
        return await ctx.send("❌ Usa: Billetera o Banko.")
    
    await ctx.send(f"✅ Balance de {member.mention} actualizado: {amount} {CURRENCY} en {msg}.")

# ---------- TIENDA ----------
@bot.command()
async def shop(ctx):
    """Muestra la tienda (si está activada)"""
    config = load_json(CONFIG_FILE)
    if not config.get("shop_active", False):
        return await ctx.send("❌ La tienda no está activa.")
    
    shop_data = load_json(SHOP_FILE)
    if not shop_data:
        return await ctx.send("❌ La tienda está vacía.")

    embed = discord.Embed(title="🛒 Tienda", color=discord.Color.blue())
    for i, (item, info) in enumerate(shop_data.items(), start=1):
        embed.add_field(
            name=f"{i}. {item}",
            value=f"Precio: {info['price']} {CURRENCY}\nRoles: {', '.join(info['roles'])}",
            inline=False
        )
    await ctx.send(embed=embed)

@bot.command()
async def buy(ctx, *, item_name: str):
    """Compra un item"""
    shop_data = load_json(SHOP_FILE)
    matches = [name for name in shop_data if item_name.lower() in name.lower()]
    
    if not matches:
        return await ctx.send("❌ No encontré ese item en la tienda.")

    if len(matches) > 1:
        options = "\n".join([f"{i+1}. {name}" for i, name in enumerate(matches)])
        await ctx.send(f"Encontré varios items:\n{options}\nResponde con el número del item que quieres.")
        
        def check(m):
            return m.author == ctx.author and m.content.isdigit()
        
        msg = await bot.wait_for("message", check=check)
        choice = int(msg.content) - 1
        if choice < 0 or choice >= len(matches):
            return await ctx.send("❌ Número inválido.")
        item_name = matches[choice]
    
    item = shop_data[item_name]
    bal = get_balance(ctx.author.id)
    if bal["wallet"] < item["price"]:
        return await ctx.send("❌ No tienes suficiente dinero en tu billetera.")

    set_balance(ctx.author.id, wallet=bal["wallet"] - item["price"])
    data = load_json(DATA_FILE)
    data[str(ctx.author.id)]["inventory"].append(item_name)
    save_json(DATA_FILE, data)
    await ctx.send(f"✅ Compraste **{item_name}** por {item['price']} {CURRENCY}")

# ---------- SETUP SHOP ----------
@bot.command()
async def shop_activate(ctx):
    if not ctx.author.guild_permissions.administrator:
        return await ctx.send("❌ No tienes permisos.")
    config = load_json(CONFIG_FILE)
    config["shop_active"] = True
    save_json(CONFIG_FILE, config)
    await ctx.send("✅ La tienda ha sido activada.")

@bot.command()
async def shop_setup(ctx, name: str, price: int, *, roles: str = ""):
    """Agregar item a la tienda"""
    if not ctx.author.guild_permissions.administrator:
        return await ctx.send("❌ No tienes permisos.")
    shop_data = load_json(SHOP_FILE)
    shop_data[name] = {"price": price, "roles": roles.split(",")}
    save_json(SHOP_FILE, shop_data)
    await ctx.send(f"✅ Item '{name}' agregado a la tienda por {price} {CURRENCY}")

# ---------- BOT READY ----------
@bot.event
async def on_ready():
    print(f"✅ Bot conectado como {bot.user}")

import os

bot.run(os.getenv("DISCORD_TOKEN"))
