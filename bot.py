import asyncio
from datetime import datetime
import os
import re
from threading import Thread
import discord
from discord import app_commands
from discord.ext import commands
from flask import Flask

# ==============================================================================
# 1. SERWER FLASK (utrzymanie aktywności na Renderze 24/7)
# ==============================================================================
app = Flask("")


@app.route("/")
def home():
  return "LSC Plusy/Minusy & Tickety Bot działa 24/7!"


def run_flask():
  port = int(os.environ.get("PORT", 10000))
  app.run(host="0.0.0.0", port=port)


def keep_alive():
  t = Thread(target=run_flask, daemon=True)
  t.start()


# ==============================================================================
# 2. KONFIGURACJA LSC (OSLORP)
# ==============================================================================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Role Zarządu LSC (uprawnione do plusów, minusów i obsługi ticketów)
ROLE_ZARZADU = {
    1143211475637387407,  # Zarząd LSC
}
ROL_PING_ZARZAD_ID = 1143211475637387407

# Opcjonalny kanał logów (None = brak osobnego kanału logów)
KANAL_LOGI_ID: int | None = None

# Opcjonalny baner pod menu ticketów (np. raw link z GitHuba; None = bez obrazka)
BANNER_TICKETY_URL: str | None = None

# Lekki stan w pamięci (bez zewnętrznych baz/plików): {user_id: liczba}
plusy_pracownikow: dict[int, int] = {}
minusy_pracownikow: dict[int, int] = {}


# ==============================================================================
# 3. FUNKCJE POMOCNICZE
# ==============================================================================
def czy_zarzad(user: discord.abc.User | discord.Member) -> bool:
  if not isinstance(user, discord.Member):
    return False
  return (
      not {role.id for role in user.roles}.isdisjoint(ROLE_ZARZADU)
      or user.guild_permissions.administrator
  )


def wyodrebnij_wielu_czlonkow(
    tekst: str, guild: discord.Guild | None
) -> list[discord.Member]:
  """Wyciąga wielu członków serwera z ciągu zawierającego @ping lub surowe ID."""
  if not guild or not tekst:
    return []
  ids = re.findall(r"(?:<@!?)?(\d{15,22})>?", tekst)
  wynik: list[discord.Member] = []
  widziane: set[int] = set()
  for raw_id in ids:
    uid = int(raw_id)
    if uid in widziane:
      continue
    widziane.add(uid)
    member = guild.get_member(uid)
    if member:
      wynik.append(member)
  return wynik


def czysta_wartosc_kodu(tekst: str) -> str:
  """Czyści tekst do bezpiecznego inline code blocka w Discordzie."""
  czysty = tekst.replace("`", "'").replace("\n", " ").strip()
  return czysty if czysty else "Brak"


def znacznik_czasu_lsc() -> str:
  teraz = datetime.now()
  return f"[{teraz.strftime('%d.%m')}][{teraz.strftime('%H:%M')}]"


async def wyslij_log(guild: discord.Guild | None, embed: discord.Embed):
  if not guild or not KANAL_LOGI_ID:
    return
  ch = guild.get_channel(KANAL_LOGI_ID)
  if isinstance(ch, discord.TextChannel):
    try:
      await ch.send(embed=embed)
    except Exception as e:
      print(f"Błąd wysyłania logu: {e}")


# ==============================================================================
# 4. SYSTEM TICKETÓW
# ==============================================================================
class ZmienNazweTicketuModal(discord.ui.Modal, title="Zmiana nazwy ticketu"):
  nowa_nazwa = discord.ui.TextInput(
      label="Nowa nazwa kanału",
      placeholder="np. 162-xavier-malibu",
      required=True,
      max_length=80,
  )

  async def on_submit(self, interaction: discord.Interaction):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może zmienić nazwę ticketu.", ephemeral=True
      )
      return
    if not isinstance(interaction.channel, discord.TextChannel):
      await interaction.response.send_message(
          "❌ Ta akcja działa tylko na kanale tekstowym.", ephemeral=True
      )
      return

    czysta = re.sub(r"[^a-z0-9\-_]+", "-", self.nowa_nazwa.value.lower()).strip(
        "-"
    )
    if not czysta:
      await interaction.response.send_message(
          "❌ Podaj poprawną nazwę kanału.", ephemeral=True
      )
      return

    await interaction.channel.edit(name=czysta)
    await interaction.response.send_message(
        f"✅ Zmieniono nazwę ticketu na **`{czysta}`**.", ephemeral=False
    )


class DodajOsobeTicketModal(discord.ui.Modal, title="Dodaj osobę do ticketu"):
  osoba_input = discord.ui.TextInput(
      label="Osoba (ping lub ID użytkownika)",
      placeholder="np. @JanKowalski lub 123456789012345678",
      required=True,
      max_length=120,
  )

  async def on_submit(self, interaction: discord.Interaction):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może dodawać osoby do ticketu.",
          ephemeral=True,
      )
      return
    if not interaction.guild or not isinstance(
        interaction.channel, discord.TextChannel
    ):
      await interaction.response.send_message(
          "❌ Ta akcja działa tylko na serwerze.", ephemeral=True
      )
      return

    members = wyodrebnij_wielu_czlonkow(self.osoba_input.value, interaction.guild)
    if not members:
      await interaction.response.send_message(
          "❌ Nie znaleziono użytkownika na serwerze (podaj ping lub ID).",
          ephemeral=True,
      )
      return

    target = members[0]
    await interaction.channel.set_permissions(
        target,
        view_channel=True,
        send_messages=True,
        read_message_history=True,
        attach_files=True,
    )
    await interaction.response.send_message(
        f"✅ Dodano {target.mention} do ticketu.", ephemeral=False
    )


class UsunOsobeTicketModal(discord.ui.Modal, title="Usuń osobę z ticketu"):
  osoba_input = discord.ui.TextInput(
      label="Osoba (ping lub ID użytkownika)",
      placeholder="np. @JanKowalski lub 123456789012345678",
      required=True,
      max_length=120,
  )

  async def on_submit(self, interaction: discord.Interaction):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może usuwać osoby z ticketu.",
          ephemeral=True,
      )
      return
    if not interaction.guild or not isinstance(
        interaction.channel, discord.TextChannel
    ):
      await interaction.response.send_message(
          "❌ Ta akcja działa tylko na serwerze.", ephemeral=True
      )
      return

    members = wyodrebnij_wielu_czlonkow(self.osoba_input.value, interaction.guild)
    if not members:
      await interaction.response.send_message(
          "❌ Nie znaleziono użytkownika na serwerze (podaj ping lub ID).",
          ephemeral=True,
      )
      return

    target = members[0]
    await interaction.channel.set_permissions(target, overwrite=None)
    await interaction.response.send_message(
        f"🔒 Usunięto {target.mention} z ticketu.", ephemeral=False
    )


class RaportDaneIcModal(
    discord.ui.Modal, title="Otwieranie Ticketu Raport — LSC"
):
  imie_nazwisko_ic = discord.ui.TextInput(
      label="Imię i nazwisko IC",
      placeholder="np. Jan Kowal",
      required=True,
      max_length=80,
  )

  async def on_submit(self, interaction: discord.Interaction):
    imie_ic = self.imie_nazwisko_ic.value.strip()
    if not imie_ic:
      await interaction.response.send_message(
          "❌ Wpisz poprawne **Imię i nazwisko IC**.", ephemeral=True
      )
      return
    await utworz_kanal_ticketu_lsc(
        interaction, kategoria_key="raport", imie_nazwisko_ic=imie_ic
    )


class PotwierdzZamkniecieTicketuView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=60)

  @discord.ui.button(
      label="Potwierdź zamknięcie",
      style=discord.ButtonStyle.danger,
      emoji="🗑️",
  )
  async def potwierdz(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może zamknąć ticket.", ephemeral=True
      )
      return
    if not isinstance(interaction.channel, discord.TextChannel):
      return

    await interaction.response.send_message("🔒 Zamykam ticket za 3 sekundy...")
    await asyncio.sleep(3)
    try:
      await interaction.channel.delete(
          reason=f"Ticket zamknięty przez {interaction.user.display_name}"
      )
    except discord.Forbidden:
      pass

  @discord.ui.button(
      label="Anuluj",
      style=discord.ButtonStyle.secondary,
  )
  async def anuluj(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.edit_message(
        content="👌 Anulowano zamykanie ticketu.", view=None
    )


class PanelAkcjiTicketuView(discord.ui.View):
  """Panel zarządzania ticketem: Przejmij (Claim), Dodaj, Usuń, Nazwa, Zamknij."""

  def __init__(self):
    super().__init__(timeout=None)

  @discord.ui.button(
      label="Przejmij (Claim)",
      style=discord.ButtonStyle.primary,
      custom_id="lsc_tt_claim",
      emoji="🙋‍♂️",
  )
  async def claim(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może przejąć ticket.", ephemeral=True
      )
      return

    button.disabled = True
    button.label = f"Przejęty: {interaction.user.display_name[:20]}"
    button.style = discord.ButtonStyle.success

    if interaction.message and interaction.message.embeds:
      embed = interaction.message.embeds[0].copy()
      embed.color = discord.Color.green()
      embed.set_footer(
          text=f"OSLORP • LSC • Przejął: {interaction.user.display_name}"
      )
      await interaction.message.edit(embed=embed, view=self)
    else:
      await interaction.message.edit(view=self)

    await interaction.response.send_message(
        f"✅ {interaction.user.mention} przejął ten ticket.", ephemeral=False
    )

  @discord.ui.button(
      label="Dodaj",
      style=discord.ButtonStyle.secondary,
      custom_id="lsc_tt_add",
      emoji="➕",
  )
  async def dodaj_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(DodajOsobeTicketModal())

  @discord.ui.button(
      label="Usuń",
      style=discord.ButtonStyle.secondary,
      custom_id="lsc_tt_remove",
      emoji="➖",
  )
  async def usun_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(UsunOsobeTicketModal())

  @discord.ui.button(
      label="Nazwa",
      style=discord.ButtonStyle.secondary,
      custom_id="lsc_tt_rename",
      emoji="✏️",
  )
  async def nazwa_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(ZmienNazweTicketuModal())

  @discord.ui.button(
      label="Zamknij",
      style=discord.ButtonStyle.danger,
      custom_id="lsc_tt_close",
      emoji="🔒",
  )
  async def zamknij_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if not czy_zarzad(interaction.user):
      await interaction.response.send_message(
          "❌ Tylko **Zarząd LSC** może zamknąć ticket.", ephemeral=True
      )
      return
    await interaction.response.send_message(
        "⚠️ Czy na pewno chcesz zamknąć i usunąć ten ticket?",
        view=PotwierdzZamkniecieTicketuView(),
        ephemeral=True,
    )


async def utworz_kanal_ticketu_lsc(
    interaction: discord.Interaction,
    kategoria_key: str,
    imie_nazwisko_ic: str | None = None,
):
  guild = interaction.guild
  if not guild or not isinstance(interaction.user, discord.Member):
    await interaction.response.send_message(
        "❌ Akcja dostępna tylko na serwerze.", ephemeral=True
    )
    return

  if kategoria_key == "raport":
    prefiks = "raport"
    nazwa_kategorii = "📋 Raporty LSC"
    tytul = "✦ LSC | OsloRP × TICKET RAPORT"
    opis = (
        f"Witaj {interaction.user.mention}!\n\n"
        "📌 **Wyślij tutaj zrzut ekranu przyjętego podania!**\n"
        "🏷️ **Wpisz `!odznaka`, aby wyświetlić więcej informacji!**\n\n"
        "**Wzór na raporty:**\n"
        "```text\n"
        "Data:\n"
        "Godzina rozpoczęcia służby:\n"
        "Godzina zakończenia służby:\n"
        "Suma:\n"
        "Suma tygodniowa:\n"
        "```"
    )
    kolor = discord.Color.gold()
  elif kategoria_key == "skarga":
    prefiks = "skarga"
    nazwa_kategorii = "⚖️ Skargi i Zgłoszenia LSC"
    tytul = "✦ LSC | OsloRP × SKARGA / INNE ZGŁOSZENIE"
    opis = (
        f"Witaj {interaction.user.mention}!\n\n"
        "**Skarga — zastosuj się do wzoru:**\n"
        "> **Data:** *kiedy wydarzyła się zgłaszana sytuacja*\n"
        "> **Osoba Zgłaszająca:** \n"
        "> **Osoba Zgłaszana:** \n"
        "> **Powód skargi:** `opis czego dotyczy skarga`\n"
        "> **Dowody SS / Klip:** "
    )
    kolor = discord.Color.gold()
  else:
    prefiks = "zarzad"
    nazwa_kategorii = "👑 Kontakt Zarząd LSC"
    tytul = "✦ LSC | OsloRP × KONTAKT ZARZĄD"
    opis = (
        f"Witaj {interaction.user.mention}!\n\n"
        "👑 **Opisz dokładnie sprawę, z którą kontaktujesz się z Zarządem"
        " LSC.** Zarząd odpowie najszybciej jak to możliwe."
    )
    kolor = discord.Color.gold()

  overwrites: dict[
      discord.Role | discord.Member, discord.PermissionOverwrite
  ] = {
      guild.default_role: discord.PermissionOverwrite(view_channel=False),
      interaction.user: discord.PermissionOverwrite(
          view_channel=True,
          send_messages=True,
          read_message_history=True,
          attach_files=True,
      ),
      guild.me: discord.PermissionOverwrite(
          view_channel=True,
          send_messages=True,
          read_message_history=True,
          manage_channels=True,
          manage_permissions=True,
      ),
  }

  for role_id in ROLE_ZARZADU:
    zarzad_role = guild.get_role(role_id)
    if zarzad_role:
      overwrites[zarzad_role] = discord.PermissionOverwrite(
          view_channel=True,
          send_messages=True,
          read_message_history=True,
          attach_files=True,
      )

  category = discord.utils.get(guild.categories, name=nazwa_kategorii)
  baza_nazwy = imie_nazwisko_ic if imie_nazwisko_ic else interaction.user.display_name
  czysta_nazwa = re.sub(
      r"[^a-z0-9\-]+",
      "-",
      f"{prefiks}-{baza_nazwy.lower()}",
  ).strip("-")[:90]
  if not czysta_nazwa:
    czysta_nazwa = f"{prefiks}-{interaction.user.id}"

  kanal = await guild.create_text_channel(
      name=czysta_nazwa,
      overwrites=overwrites,
      category=category,
      reason=f"Ticket LSC ({prefiks}) otwarty przez {interaction.user}",
  )

  embed = discord.Embed(
      title=tytul,
      description=opis,
      color=kolor,
      timestamp=datetime.now(),
  )
  if kategoria_key == "raport" and imie_nazwisko_ic:
    embed.add_field(
        name="👤 Imię i nazwisko IC",
        value=f"```{imie_nazwisko_ic}```",
        inline=False,
    )
  embed.set_footer(
      text="OSLORP • LSC • Zarządzanie ticketem przyciskami poniżej"
  )

  await kanal.send(
      content=f"🔔 <@&{ROL_PING_ZARZAD_ID}> | {interaction.user.mention}",
      embed=embed,
      view=PanelAkcjiTicketuView(),
      allowed_mentions=discord.AllowedMentions(
          roles=True, users=True, everyone=False
      ),
  )
  await interaction.response.send_message(
      f"✅ Utworzono ticket: {kanal.mention}", ephemeral=True
  )


class WyborKategoriiTicketuSelect(discord.ui.Select):

  def __init__(self):
    options = [
        discord.SelectOption(
            label="Ticket Raport",
            description="Wpisz Imię i nazwisko IC oraz wyślij SS podania",
            value="raport",
            emoji="📋",
        ),
        discord.SelectOption(
            label="Skarga / Inne zgłoszenie",
            description="Wypełnij wzór skargi i załącz dowody SS / Klip",
            value="skarga",
            emoji="⚖️",
        ),
        discord.SelectOption(
            label="Kontakt Zarząd",
            description="Bezpośredni kontakt z Zarządem LSC",
            value="kontakt_zarzad",
            emoji="👑",
        ),
    ]
    super().__init__(
        placeholder="🔧 · Wybierz Interesującą Cię Kategorię!",
        min_values=1,
        max_values=1,
        options=options,
        custom_id="lsc_ticket_category_select",
    )

  async def callback(self, interaction: discord.Interaction):
    wybrana = self.values[0]
    if wybrana == "raport":
      await interaction.response.send_modal(RaportDaneIcModal())
    else:
      await utworz_kanal_ticketu_lsc(interaction, wybrana)


class PanelTworzeniaTicketowView(discord.ui.View):
  """Panel otwierania ticketów LSC w stylu rozwijanego menu."""

  def __init__(self):
    super().__init__(timeout=None)
    self.add_item(WyborKategoriiTicketuSelect())


def zbuduj_embed_panelu_ticketow(guild: discord.Guild | None) -> discord.Embed:
  opis = (
      "📋 *· Jeżeli chcesz **otworzyć** ticketa, to **wybierz** odpowiednią"
      " opcję z **menu poniżej**.*\n\n"
      "**Raporty**\n"
      "× [ 📋 ] × **Ticket Raport**\n"
      "↳ *Podaj **Imię i nazwisko IC** oraz wyślij zrzut ekranu potwierdzający"
      " przyjęcie podania!*\n"
      "× [ ⚖️ ] × **Skarga / Inne zgłoszenie**\n"
      "↳ *W tickecie zastosuj się do wzoru i dokładnie opisz zgłaszaną"
      " sytuację*\n\n"
      "**Zarząd**\n"
      "× [ 👑 ] × **Kontakt Zarząd**\n"
      "↳ *Kontakt z Zarządem LSC w sprawach organizacyjnych i kadrowych*"
  )
  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × TICKETY",
      description=opis,
      color=discord.Color.gold(),
  )
  if BANNER_TICKETY_URL:
    embed.set_image(url=BANNER_TICKETY_URL)
  embed.set_footer(
      text="© 2026 🔧 LSC 🔧 | OsloRP × Panel Ticketów",
      icon_url=guild.icon.url if guild and guild.icon else None,
  )
  return embed


# ==============================================================================
# 5. URUCHAMIANIE BOTA I REJESTRACJA PERSISTENT VIEWS
# ==============================================================================
@bot.event
async def on_ready():
  bot.add_view(PanelTworzeniaTicketowView())
  bot.add_view(PanelAkcjiTicketuView())

  print(f"Zalogowano jako {bot.user} (LSC Plusy/Minusy & Tickety)")
  try:
    for guild in bot.guilds:
      bot.tree.clear_commands(guild=guild)
      await bot.tree.sync(guild=guild)

    synced = await bot.tree.sync()
    print(f"Zsynchronizowano {len(synced)} komend ukośnika.")
  except Exception as e:
    print(f"Błąd synchronizacji komend: {e}")


# ==============================================================================
# 6. KOMENDY: PLUS, PLUSY, MINUS, MINUSY + TICKETY
# ==============================================================================
@bot.tree.command(
    name="plus", description="[Zarząd] Nadaj +1 plusa wybranej osobie (LSC)"
)
@app_commands.describe(
    osoba="Pracownik, któremu nadajesz plusa",
    powod="Powód przyznania plusa",
)
async def plus_cmd(
    interaction: discord.Interaction, osoba: discord.Member, powod: str
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może nadawać plusy.", ephemeral=True
    )
    return

  plusy_pracownikow[osoba.id] = plusy_pracownikow.get(osoba.id, 0) + 1
  stan = plusy_pracownikow[osoba.id]
  powod_czysty = czysta_wartosc_kodu(powod)
  pracownik_czysty = czysta_wartosc_kodu(osoba.display_name)
  nadajacy_czysty = czysta_wartosc_kodu(interaction.user.display_name)

  opis = (
      "👤 **INFORMACJE O PRACOWNIKU**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      f"🪪 · **Pracownik:** `{pracownik_czysty}` ({osoba.mention})\n"
      "➕ · **Nadano Plusów:** `1`\n"
      f"⭐ · **Aktualny Stan Plusów:** `{stan}`\n"
      f"📝 · **Powód Nadania:** `{powod_czysty}`\n\n"
      "📋 **DODATKOWE INFORMACJE**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      f"👑 · **Przyznał:** `{znacznik_czasu_lsc()} {nadajacy_czysty}`"
  )

  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × PLUSY",
      description=opis,
      color=discord.Color.from_str("#2ECC71"),
      timestamp=datetime.now(),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

  await interaction.response.send_message(
      content=osoba.mention,
      embed=embed,
      allowed_mentions=discord.AllowedMentions(users=True),
  )
  await wyslij_log(interaction.guild, embed)


@bot.tree.command(
    name="plusy",
    description="[Zarząd] Nadaj +1 plusa wielu osobom naraz (LSC)",
)
@app_commands.describe(
    osoby="Wklej pingi lub ID osób, np. @osoba1 @osoba2 @osoba3",
    powod="Wspólny powód przyznania plusów",
)
async def plusy_cmd(
    interaction: discord.Interaction, osoby: str, powod: str
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może nadawać plusy.", ephemeral=True
    )
    return

  members = wyodrebnij_wielu_czlonkow(osoby, interaction.guild)
  if not members:
    await interaction.response.send_message(
        "❌ Nie rozpoznano żadnych osób. Wklej pingi `@osoba` lub ID"
        " użytkowników.",
        ephemeral=True,
    )
    return

  powod_czysty = czysta_wartosc_kodu(powod)
  nadajacy_czysty = czysta_wartosc_kodu(interaction.user.display_name)
  linie_osob: list[str] = []
  for m in members:
    plusy_pracownikow[m.id] = plusy_pracownikow.get(m.id, 0) + 1
    linie_osob.append(
        f"⭐ · {m.mention} — aktualnie: `{plusy_pracownikow[m.id]}`"
    )

  pings = " ".join(m.mention for m in members)
  opis = (
      "👥 **INFORMACJE O PRACOWNIKACH**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      "➕ · **Nadano Plusów:** `1` / osoba\n"
      f"📝 · **Powód Nadania:** `{powod_czysty}`\n\n"
      + "\n".join(linie_osob)
      + "\n\n"
      "📋 **DODATKOWE INFORMACJE**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      f"👑 · **Przyznał:** `{znacznik_czasu_lsc()} {nadajacy_czysty}`"
  )

  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × PLUSY GRUPOWE",
      description=opis,
      color=discord.Color.from_str("#2ECC71"),
      timestamp=datetime.now(),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

  await interaction.response.send_message(
      content=pings,
      embed=embed,
      allowed_mentions=discord.AllowedMentions(users=True),
  )
  await wyslij_log(interaction.guild, embed)


@bot.tree.command(
    name="minus", description="[Zarząd] Nadaj +1 minusa wybranej osobie (LSC)"
)
@app_commands.describe(
    osoba="Pracownik, któremu nadajesz minusa",
    powod="Powód przyznania minusa",
)
async def minus_cmd(
    interaction: discord.Interaction, osoba: discord.Member, powod: str
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może nadawać minusy.", ephemeral=True
    )
    return

  minusy_pracownikow[osoba.id] = minusy_pracownikow.get(osoba.id, 0) + 1
  stan = minusy_pracownikow[osoba.id]
  powod_czysty = czysta_wartosc_kodu(powod)
  pracownik_czysty = czysta_wartosc_kodu(osoba.display_name)
  nadajacy_czysty = czysta_wartosc_kodu(interaction.user.display_name)

  opis = (
      "👤 **INFORMACJE O PRACOWNIKU**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      f"🪪 · **Pracownik:** `{pracownik_czysty}` ({osoba.mention})\n"
      "➖ · **Nadano Minusów:** `1`\n"
      f"🔻 · **Aktualny Stan Minusów:** `{stan}`\n"
      f"📝 · **Powód Nadania:** `{powod_czysty}`\n\n"
      "📋 **DODATKOWE INFORMACJE**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      f"👑 · **Przyznał:** `{znacznik_czasu_lsc()} {nadajacy_czysty}`"
  )

  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × MINUSY",
      description=opis,
      color=discord.Color.from_str("#E74C3C"),
      timestamp=datetime.now(),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

  await interaction.response.send_message(
      content=osoba.mention,
      embed=embed,
      allowed_mentions=discord.AllowedMentions(users=True),
  )
  await wyslij_log(interaction.guild, embed)


@bot.tree.command(
    name="minusy",
    description="[Zarząd] Nadaj +1 minusa wielu osobom naraz (LSC)",
)
@app_commands.describe(
    osoby="Wklej pingi lub ID osób, np. @osoba1 @osoba2 @osoba3",
    powod="Wspólny powód przyznania minusów",
)
async def minusy_cmd(
    interaction: discord.Interaction, osoby: str, powod: str
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może nadawać minusy.", ephemeral=True
    )
    return

  members = wyodrebnij_wielu_czlonkow(osoby, interaction.guild)
  if not members:
    await interaction.response.send_message(
        "❌ Nie rozpoznano żadnych osób. Wklej pingi `@osoba` lub ID"
        " użytkowników.",
        ephemeral=True,
    )
    return

  powod_czysty = czysta_wartosc_kodu(powod)
  nadajacy_czysty = czysta_wartosc_kodu(interaction.user.display_name)
  linie_osob: list[str] = []
  for m in members:
    minusy_pracownikow[m.id] = minusy_pracownikow.get(m.id, 0) + 1
    linie_osob.append(
        f"🔻 · {m.mention} — aktualnie: `{minusy_pracownikow[m.id]}`"
    )

  pings = " ".join(m.mention for m in members)
  opis = (
      "👥 **INFORMACJE O PRACOWNIKACH**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      "➖ · **Nadano Minusów:** `1` / osoba\n"
      f"📝 · **Powód Nadania:** `{powod_czysty}`\n\n"
      + "\n".join(linie_osob)
      + "\n\n"
      "📋 **DODATKOWE INFORMACJE**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      f"👑 · **Przyznał:** `{znacznik_czasu_lsc()} {nadajacy_czysty}`"
  )

  embed = discord.Embed(
      title="🔧 LSC 🔧 | OsloRP × MINUSY GRUPOWE",
      description=opis,
      color=discord.Color.from_str("#E74C3C"),
      timestamp=datetime.now(),
  )
  embed.set_footer(text="© 2026 🔧 LSC 🔧 | OsloRP × System Kadrowy")

  await interaction.response.send_message(
      content=pings,
      embed=embed,
      allowed_mentions=discord.AllowedMentions(users=True),
  )
  await wyslij_log(interaction.guild, embed)


# --- KOMENDY TICKET TOOL ---
@bot.tree.command(
    name="ticket_panel",
    description="[Zarząd] Wyślij panel otwierania ticketów LSC",
)
async def ticket_panel_cmd(interaction: discord.Interaction):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może wysłać panel ticketów.", ephemeral=True
    )
    return

  embed = zbuduj_embed_panelu_ticketow(interaction.guild)
  await interaction.channel.send(embed=embed, view=PanelTworzeniaTicketowView())
  await interaction.response.send_message(
      "✅ Wysłano panel ticketów.", ephemeral=True
  )


@bot.tree.command(
    name="add", description="[Zarząd] Dodaj użytkownika do obecnego ticketu"
)
@app_commands.describe(osoba="Użytkownik do dodania")
async def ticket_add_cmd(
    interaction: discord.Interaction, osoba: discord.Member
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień!", ephemeral=True
    )
    return
  if not isinstance(interaction.channel, discord.TextChannel):
    return
  await interaction.channel.set_permissions(
      osoba,
      view_channel=True,
      send_messages=True,
      read_message_history=True,
      attach_files=True,
  )
  await interaction.response.send_message(
      f"✅ Dodano {osoba.mention} do ticketu."
  )


@bot.tree.command(
    name="remove", description="[Zarząd] Usuń użytkownika z obecnego ticketu"
)
@app_commands.describe(osoba="Użytkownik do usunięcia")
async def ticket_remove_cmd(
    interaction: discord.Interaction, osoba: discord.Member
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień!", ephemeral=True
    )
    return
  if not isinstance(interaction.channel, discord.TextChannel):
    return
  await interaction.channel.set_permissions(osoba, overwrite=None)
  await interaction.response.send_message(
      f"🔒 Usunięto {osoba.mention} z ticketu."
  )


@bot.tree.command(
    name="rename", description="[Zarząd] Zmień nazwę obecnego kanału ticketu"
)
@app_commands.describe(nazwa="Nowa nazwa kanału")
async def ticket_rename_cmd(interaction: discord.Interaction, nazwa: str):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień!", ephemeral=True
    )
    return
  if not isinstance(interaction.channel, discord.TextChannel):
    return
  czysta = re.sub(r"[^a-z0-9\-_]+", "-", nazwa.lower()).strip("-")
  if not czysta:
    await interaction.response.send_message(
        "❌ Podaj poprawną nazwę.", ephemeral=True
    )
    return
  await interaction.channel.edit(name=czysta)
  await interaction.response.send_message(
      f"✅ Zmieniono nazwę ticketu na **`{czysta}`**."
  )


@bot.tree.command(
    name="close", description="[Zarząd] Zamknij i usuń obecny ticket"
)
async def ticket_close_cmd(interaction: discord.Interaction):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Brak uprawnień!", ephemeral=True
    )
    return
  if not isinstance(interaction.channel, discord.TextChannel):
    return
  await interaction.response.send_message(
      "🔒 Ticket zostanie zamknięty za 3 sekundy..."
  )
  await asyncio.sleep(3)
  await interaction.channel.delete(
      reason=f"Ticket zamknięty przez {interaction.user.display_name}"
  )


# ==============================================================================
# 7. URUCHOMIENIE
# ==============================================================================
keep_alive()

TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
  print(
      "❌ Błąd krytyczny: Nie znaleziono zmiennej środowiskowej DISCORD_TOKEN!"
  )
else:
  bot.run(TOKEN)
