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
  return "LSC Kadra & Tickety Bot działa 24/7!"


def run_flask():
  port = int(os.environ.get("PORT", 10000))
  app.run(host="0.0.0.0", port=port)


def keep_alive():
  t = Thread(target=run_flask, daemon=True)
  t.start()


# ==============================================================================
# 2. KONFIGURACJA RÓL, HIERARCHII I KANAŁÓW LSC (OSLORP)
# ==============================================================================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Role Zarządu LSC (uprawnione do plusów, minusów, awansów, degradacji, lotów i ticketów)
ROLE_ZARZADU = {
    1143211475637387407,  # Zarząd LSC
}
ROL_PING_ZARZAD_ID = 1143211475637387407

# Opcjonalny kanał logów kadrowych (None = brak osobnego kanału logów)
KANAL_LOGI_KADROWE_ID: int | None = None

# Opcjonalny baner pod menu ticketów (np. raw link z GitHuba; None = bez obrazka)
BANNER_TICKETY_URL: str | None = None

# Hierarchia rang LSC od NAJNIŻSZEJ do NAJWYŻSZEJ (do /awans, /awansy, /degrad, /degrady)
HIERARCHIA_RANG_LSC: list[tuple[str, int]] = [
    ("Praktykant", 1100855989256863764),
    ("Młodszy Mechanik", 1100855942725251112),
    ("Mechanik", 1212508173269737512),
    ("Starszy Mechanik", 1100855739586719904),
    ("Fachowiec", 1100855741126017226),
    ("Majster", 1100855738324242523),
    ("Trial Inżynier", 1386424398759723019),
    ("Inżynier", 1300900654323339295),
    ("Kierownik", 1100716566250791035),
    ("Asystent Szefa Mechanika", 1100716295806275668),
    ("Zastępca Szefa Mechanika", 1100716192701878333),
    ("Szef Mechanika", 1100715969439084575),
]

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


def wyodrebnij_pingi_lub_id(tekst: str) -> list[str]:
  """Zwraca listę sformatowanych pingów z tekstu (nawet jeśli osoby nie ma w cache)."""
  if not tekst:
    return []
  ids = re.findall(r"(?:<@!?)?(\d{15,22})>?", tekst)
  wynik: list[str] = []
  widziane: set[str] = set()
  for uid in ids:
    if uid in widziane:
      continue
    widziane.add(uid)
    wynik.append(f"<@{uid}>")
  return wynik


def znajdz_aktualny_stopien_rangi(member: discord.Member) -> int:
  """Zwraca najwyższy indeks rangi z HIERARCHIA_RANG_LSC (-1 jeśli brak)."""
  user_role_ids = {r.id for r in member.roles}
  highest_idx = -1
  for idx, (_, role_id) in enumerate(HIERARCHIA_RANG_LSC):
    if role_id in user_role_ids:
      highest_idx = idx
  return highest_idx


async def przesun_range_pracownika(
    guild: discord.Guild,
    pracownik: discord.Member,
    kierunek: int,
    nadajacy: discord.Member,
) -> tuple[bool, str, str | None, str | None]:
  """Przesuwa rangę o +1 (awans) lub -1 (degrad) w HIERARCHIA_RANG_LSC.

  Zwraca: (sukces, komunikat_bledu_lub_info, stara_nazwa, nowa_nazwa)
  """
  idx = znajdz_aktualny_stopien_rangi(pracownik)
  if idx == -1:
    return (
        False,
        f"{pracownik.mention} nie posiada żadnej rangi z hierarchii LSC.",
        None,
        None,
    )

  nowy_idx = idx + kierunek
  if nowy_idx < 0:
    return (
        False,
        f"{pracownik.mention} posiada już najniższą rangę w hierarchii LSC.",
        None,
        None,
    )
  if nowy_idx >= len(HIERARCHIA_RANG_LSC):
    return (
        False,
        f"{pracownik.mention} posiada już najwyższą rangę w hierarchii LSC.",
        None,
        None,
    )

  stara_nazwa, stara_role_id = HIERARCHIA_RANG_LSC[idx]
  nowa_nazwa, nowa_role_id = HIERARCHIA_RANG_LSC[nowy_idx]
  stara_rola = guild.get_role(stara_role_id)
  nowa_rola = guild.get_role(nowa_role_id)

  if not nowa_rola:
    return (
        False,
        f"Nie znaleziono roli `{nowa_nazwa}` na serwerze.",
        stara_nazwa,
        nowa_nazwa,
    )

  try:
    if stara_rola and stara_rola in pracownik.roles:
      await pracownik.remove_roles(
          stara_rola,
          reason=f"Zmiana rangi LSC ({kierunek:+d}) przez {nadajacy.display_name}",
      )
    await pracownik.add_roles(
        nowa_rola,
        reason=f"Zmiana rangi LSC ({kierunek:+d}) przez {nadajacy.display_name}",
    )
  except discord.Forbidden:
    return (
        False,
        f"Brak uprawnień bota do zmiany ról dla {pracownik.mention}.",
        stara_nazwa,
        nowa_nazwa,
    )

  return True, "OK", stara_nazwa, nowa_nazwa


async def zdejmij_role_z_hierarchii(
    guild: discord.Guild,
    pracownik: discord.Member,
    nadajacy: discord.Member,
) -> tuple[bool, list[str]]:
  """Zdejmuje wszystkie rangi z HIERARCHIA_RANG_LSC (wylot z kadry LSC)."""
  do_zdjecia: list[discord.Role] = []
  usuniete_nazwy: list[str] = []

  for nazwa, role_id in HIERARCHIA_RANG_LSC:
    rola = guild.get_role(role_id)
    if rola and rola in pracownik.roles:
      do_zdjecia.append(rola)
      usuniete_nazwy.append(nazwa)

  if not do_zdjecia:
    return False, []

  try:
    await pracownik.remove_roles(
        *do_zdjecia, reason=f"Wylot LSC przez {nadajacy.display_name}"
    )
  except discord.Forbidden:
    return False, usuniete_nazwy

  return True, usuniete_nazwy


def zbuduj_sekcje_podsumowania(
    awanse_pingi: list[str],
    degrady_pingi: list[str],
    loty_pingi: list[str],
) -> str:
  """Buduje treść podsumowania dokładnie w stylu zrzutu ekranu."""
  decyzja_linia = f"*Decyzja* <@&{ROL_PING_ZARZAD_ID}>"
  sekcje: list[str] = []

  if awanse_pingi:
    sekcje.append(f"## AWANSE\n{' '.join(awanse_pingi)}\n{decyzja_linia}")
  if degrady_pingi:
    sekcje.append(f"## DEGRADY\n{' '.join(degrady_pingi)}\n{decyzja_linia}")
  if loty_pingi:
    sekcje.append(f"## LOTY\n{' '.join(loty_pingi)}\n{decyzja_linia}")

  return "\n\n".join(sekcje)


async def wyslij_log_kadrowy(
    guild: discord.Guild | None,
    embed: discord.Embed | None = None,
    content: str | None = None,
):
  if not guild or not KANAL_LOGI_KADROWE_ID:
    return
  ch = guild.get_channel(KANAL_LOGI_KADROWE_ID)
  if isinstance(ch, discord.TextChannel):
    try:
      await ch.send(
          content=content,
          embed=embed,
          allowed_mentions=discord.AllowedMentions(
              users=True, roles=True, everyone=False
          ),
      )
    except Exception as e:
      print(f"Błąd wysyłania logu kadrowego: {e}")


# ==============================================================================
# 4. SYSTEM TICKETÓW (MENU WYBORU + TICKET TOOL STYLE)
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
):
  guild = interaction.guild
  if not guild or not isinstance(interaction.user, discord.Member):
    await interaction.response.send_message(
        "❌ Akcja dostępna tylko na serwerze.", ephemeral=True
    )
    return

  konfiguracja_kategorii = {
      "raport": (
          "raport",
          "📋 Raporty LSC",
          "✦ LSC | OsloRP × TICKET RAPORT",
          (
              f"Witaj {interaction.user.mention}!\n\n"
              "📌 **Pamiętaj aby wysłać na nim zrzut ekranu potwierdzający"
              " przyjęcie podania!**"
          ),
      ),
      "skarga": (
          "skarga",
          "⚖️ Skargi i Zgłoszenia LSC",
          "✦ LSC | OsloRP × SKARGA / INNE ZGŁOSZENIE",
          (
              f"Witaj {interaction.user.mention}!\n\n"
              "📝 **W tickecie prosimy dokładnie opisać zgłaszaną sytuację**"
              " oraz dołączyć ewentualne dowody / zrzuty ekranu."
          ),
      ),
      "kontakt_zarzad": (
          "zarzad",
          "👑 Kontakt Zarząd LSC",
          "✦ LSC | OsloRP × KONTAKT ZARZĄD",
          (
              f"Witaj {interaction.user.mention}!\n\n"
              "👑 **Opisz dokładnie sprawę, z którą kontaktujesz się z Zarządem"
              " LSC.** Zarząd odpowie najszybciej jak to możliwe."
          ),
      ),
  }

  prefiks, nazwa_kategorii, tytul, opis = konfiguracja_kategorii.get(
      kategoria_key, konfiguracja_kategorii["kontakt_zarzad"]
  )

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
  czysta_nazwa = re.sub(
      r"[^a-z0-9\-]+",
      "-",
      f"{prefiks}-{interaction.user.display_name.lower()}",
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
      color=discord.Color.gold(),
      timestamp=datetime.now(),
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
            description="Wyślij SS potwierdzający przyjęcie podania",
            value="raport",
            emoji="📋",
        ),
        discord.SelectOption(
            label="Skarga / Inne zgłoszenie",
            description="Dokładnie opisz zgłaszaną sytuację",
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
      "↳ *Pamiętaj aby wysłać na nim zrzut ekranu potwierdzający przyjęcie"
      " podania!*\n"
      "× [ ⚖️ ] × **Skarga / Inne zgłoszenie**\n"
      "↳ *W tickecie prosimy dokładnie opisać zgłaszaną sytuację*\n\n"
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

  print(f"Zalogowano jako {bot.user} (LSC Kadra & Tickety)")
  try:
    for guild in bot.guilds:
      bot.tree.clear_commands(guild=guild)
      await bot.tree.sync(guild=guild)

    synced = await bot.tree.sync()
    print(f"Zsynchronizowano {len(synced)} komend ukośnika.")
  except Exception as e:
    print(f"Błąd synchronizacji komend: {e}")


# ==============================================================================
# 6. KOMENDY: PLUSY, MINUSY, AWANSE, DEGRADACJE, LOTY, PODSUMOWANIE, TICKETY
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
  powod_czysty = powod.strip()

  embed = discord.Embed(
      title="➕ PLUS DLA PRACOWNIKA • LSC (OSLORP)",
      description=(
          f"Pracownik {osoba.mention} otrzymał **+1 plusa** od"
          f" {interaction.user.mention}."
      ),
      color=discord.Color.green(),
      timestamp=datetime.now(),
  )
  embed.add_field(name="👤 Pracownik", value=osoba.mention, inline=True)
  embed.add_field(name="⭐ Aktualnie plusów", value=f"**{stan}**", inline=True)
  embed.add_field(name="📝 Powód", value=f"**{powod_czysty}**", inline=False)
  embed.set_footer(
      text=f"OSLORP • LSC • Przyznał: {interaction.user.display_name}"
  )

  await interaction.response.send_message(
      content=osoba.mention,
      embed=embed,
      allowed_mentions=discord.AllowedMentions(users=True),
  )
  await wyslij_log_kadrowy(interaction.guild, embed=embed)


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

  powod_czysty = powod.strip()
  linie_osob: list[str] = []
  for m in members:
    plusy_pracownikow[m.id] = plusy_pracownikow.get(m.id, 0) + 1
    linie_osob.append(
        f"• {m.mention} — aktualnie **{plusy_pracownikow[m.id]}** plus(ów)"
    )

  pings = " ".join(m.mention for m in members)
  embed = discord.Embed(
      title="➕ PLUSY DLA PRACOWNIKÓW • LSC (OSLORP)",
      description=(
          f"Zarząd {interaction.user.mention} przyznał **+1 plusa** dla"
          f" **{len(members)}** osób:"
      ),
      color=discord.Color.green(),
      timestamp=datetime.now(),
  )
  embed.add_field(name="👥 Wyróżnieni", value="\n".join(linie_osob), inline=False)
  embed.add_field(name="📝 Powód", value=f"**{powod_czysty}**", inline=False)
  embed.set_footer(
      text=f"OSLORP • LSC • Przyznał: {interaction.user.display_name}"
  )

  await interaction.response.send_message(
      content=pings,
      embed=embed,
      allowed_mentions=discord.AllowedMentions(users=True),
  )
  await wyslij_log_kadrowy(interaction.guild, embed=embed)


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
  powod_czysty = powod.strip()

  embed = discord.Embed(
      title="➖ MINUS DLA PRACOWNIKA • LSC (OSLORP)",
      description=(
          f"Pracownik {osoba.mention} otrzymał **+1 minusa** od"
          f" {interaction.user.mention}."
      ),
      color=discord.Color.red(),
      timestamp=datetime.now(),
  )
  embed.add_field(name="👤 Pracownik", value=osoba.mention, inline=True)
  embed.add_field(name="🔻 Aktualnie minusów", value=f"**{stan}**", inline=True)
  embed.add_field(name="📝 Powód", value=f"**{powod_czysty}**", inline=False)
  embed.set_footer(
      text=f"OSLORP • LSC • Przyznał: {interaction.user.display_name}"
  )

  await interaction.response.send_message(
      content=osoba.mention,
      embed=embed,
      allowed_mentions=discord.AllowedMentions(users=True),
  )
  await wyslij_log_kadrowy(interaction.guild, embed=embed)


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

  powod_czysty = powod.strip()
  linie_osob: list[str] = []
  for m in members:
    minusy_pracownikow[m.id] = minusy_pracownikow.get(m.id, 0) + 1
    linie_osob.append(
        f"• {m.mention} — aktualnie **{minusy_pracownikow[m.id]}** minus(ów)"
    )

  pings = " ".join(m.mention for m in members)
  embed = discord.Embed(
      title="➖ MINUSY DLA PRACOWNIKÓW • LSC (OSLORP)",
      description=(
          f"Zarząd {interaction.user.mention} przyznał **+1 minusa** dla"
          f" **{len(members)}** osób:"
      ),
      color=discord.Color.red(),
      timestamp=datetime.now(),
  )
  embed.add_field(name="👥 Osoby", value="\n".join(linie_osob), inline=False)
  embed.add_field(name="📝 Powód", value=f"**{powod_czysty}**", inline=False)
  embed.set_footer(
      text=f"OSLORP • LSC • Przyznał: {interaction.user.display_name}"
  )

  await interaction.response.send_message(
      content=pings,
      embed=embed,
      allowed_mentions=discord.AllowedMentions(users=True),
  )
  await wyslij_log_kadrowy(interaction.guild, embed=embed)


# --- AWANSE I DEGRADACJE PO ROLACH (POJEDYNCZE I GRUPOWE) + LOTY ---
@bot.tree.command(
    name="awans",
    description="[Zarząd] Awansuj pracownika o 1 stopień w hierarchii ról LSC",
)
@app_commands.describe(
    pracownik="Pracownik do awansu",
    powod="Opcjonalny powód awansu",
)
async def awans_cmd(
    interaction: discord.Interaction,
    pracownik: discord.Member,
    powod: str | None = None,
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może awansować pracowników.", ephemeral=True
    )
    return
  if not interaction.guild or not isinstance(interaction.user, discord.Member):
    return

  ok, info, stara_nazwa, nowa_nazwa = await przesun_range_pracownika(
      interaction.guild, pracownik, +1, interaction.user
  )
  if not ok:
    await interaction.response.send_message(f"❌ {info}", ephemeral=True)
    return

  tresc = (
      f"## AWANSE\n{pracownik.mention} *({stara_nazwa} ➔"
      f" {nowa_nazwa})*\n*Decyzja* <@&{ROL_PING_ZARZAD_ID}>"
  )
  if powod and powod.strip():
    tresc += f"\n*Powód:* {powod.strip()}"

  await interaction.response.send_message(
      content=tresc,
      allowed_mentions=discord.AllowedMentions(
          users=True, roles=True, everyone=False
      ),
  )
  await wyslij_log_kadrowy(interaction.guild, content=tresc)


@bot.tree.command(
    name="awansy",
    description=(
        "[Zarząd] Awansuj wielu pracowników naraz o 1 stopień w hierarchii ról"
        " LSC"
    ),
)
@app_commands.describe(
    osoby="Wklej pingi lub ID osób do awansu, np. @osoba1 @osoba2 @osoba3",
    powod="Opcjonalny wspólny powód awansów",
)
async def awansy_cmd(
    interaction: discord.Interaction, osoby: str, powod: str | None = None
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może awansować pracowników.", ephemeral=True
    )
    return
  if not interaction.guild or not isinstance(interaction.user, discord.Member):
    return

  members = wyodrebnij_wielu_czlonkow(osoby, interaction.guild)
  if not members:
    await interaction.response.send_message(
        "❌ Nie rozpoznano żadnych osób. Wklej pingi `@osoba` lub ID.",
        ephemeral=True,
    )
    return

  awansowani: list[str] = []
  bledy: list[str] = []

  for m in members:
    ok, info, _, _ = await przesun_range_pracownika(
        interaction.guild, m, +1, interaction.user
    )
    if ok:
      awansowani.append(m.mention)
    else:
      bledy.append(info)

  if not awansowani:
    await interaction.response.send_message(
        "❌ Nikogo nie udało się awansować:\n" + "\n".join(f"• {b}" for b in bledy),
        ephemeral=True,
    )
    return

  tresc = (
      f"## AWANSE\n{' '.join(awansowani)}\n*Decyzja* <@&{ROL_PING_ZARZAD_ID}>"
  )
  if powod and powod.strip():
    tresc += f"\n*Powód:* {powod.strip()}"

  await interaction.response.send_message(
      content=tresc,
      allowed_mentions=discord.AllowedMentions(
          users=True, roles=True, everyone=False
      ),
  )
  await wyslij_log_kadrowy(interaction.guild, content=tresc)

  if bledy:
    await interaction.followup.send(
        "⚠️ Pominięto przy awansie:\n" + "\n".join(f"• {b}" for b in bledy),
        ephemeral=True,
    )


@bot.tree.command(
    name="degrad",
    description="[Zarząd] Zdegraduj pracownika o 1 stopień w hierarchii ról LSC",
)
@app_commands.describe(
    pracownik="Pracownik do degradacji",
    powod="Opcjonalny powód degradacji",
)
async def degrad_cmd(
    interaction: discord.Interaction,
    pracownik: discord.Member,
    powod: str | None = None,
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może degradować pracowników.", ephemeral=True
    )
    return
  if not interaction.guild or not isinstance(interaction.user, discord.Member):
    return

  ok, info, stara_nazwa, nowa_nazwa = await przesun_range_pracownika(
      interaction.guild, pracownik, -1, interaction.user
  )
  if not ok:
    await interaction.response.send_message(f"❌ {info}", ephemeral=True)
    return

  tresc = (
      f"## DEGRADY\n{pracownik.mention} *({stara_nazwa} ➔"
      f" {nowa_nazwa})*\n*Decyzja* <@&{ROL_PING_ZARZAD_ID}>"
  )
  if powod and powod.strip():
    tresc += f"\n*Powód:* {powod.strip()}"

  await interaction.response.send_message(
      content=tresc,
      allowed_mentions=discord.AllowedMentions(
          users=True, roles=True, everyone=False
      ),
  )
  await wyslij_log_kadrowy(interaction.guild, content=tresc)


@bot.tree.command(
    name="degrady",
    description=(
        "[Zarząd] Zdegraduj wielu pracowników naraz o 1 stopień w hierarchii"
        " ról LSC"
    ),
)
@app_commands.describe(
    osoby="Wklej pingi lub ID osób do degradacji, np. @osoba1 @osoba2 @osoba3",
    powod="Opcjonalny wspólny powód degradacji",
)
async def degrady_cmd(
    interaction: discord.Interaction, osoby: str, powod: str | None = None
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może degradować pracowników.", ephemeral=True
    )
    return
  if not interaction.guild or not isinstance(interaction.user, discord.Member):
    return

  members = wyodrebnij_wielu_czlonkow(osoby, interaction.guild)
  if not members:
    await interaction.response.send_message(
        "❌ Nie rozpoznano żadnych osób. Wklej pingi `@osoba` lub ID.",
        ephemeral=True,
    )
    return

  zdegradowani: list[str] = []
  bledy: list[str] = []

  for m in members:
    ok, info, _, _ = await przesun_range_pracownika(
        interaction.guild, m, -1, interaction.user
    )
    if ok:
      zdegradowani.append(m.mention)
    else:
      bledy.append(info)

  if not zdegradowani:
    await interaction.response.send_message(
        "❌ Nikogo nie udało się zdegradować:\n"
        + "\n".join(f"• {b}" for b in bledy),
        ephemeral=True,
    )
    return

  tresc = (
      f"## DEGRADY\n{' '.join(zdegradowani)}\n*Decyzja*"
      f" <@&{ROL_PING_ZARZAD_ID}>"
  )
  if powod and powod.strip():
    tresc += f"\n*Powód:* {powod.strip()}"

  await interaction.response.send_message(
      content=tresc,
      allowed_mentions=discord.AllowedMentions(
          users=True, roles=True, everyone=False
      ),
  )
  await wyslij_log_kadrowy(interaction.guild, content=tresc)

  if bledy:
    await interaction.followup.send(
        "⚠️ Pominięto przy degradacji:\n"
        + "\n".join(f"• {b}" for b in bledy),
        ephemeral=True,
    )


@bot.tree.command(
    name="lot",
    description="[Zarząd] Zdejmij rangi pracownicze LSC wybranej osobie (LOT)",
)
@app_commands.describe(
    pracownik="Pracownik wylatujący z kadry LSC",
    powod="Opcjonalny powód",
)
async def lot_cmd(
    interaction: discord.Interaction,
    pracownik: discord.Member,
    powod: str | None = None,
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może przeprowadzać loty.", ephemeral=True
    )
    return
  if not interaction.guild or not isinstance(interaction.user, discord.Member):
    return

  ok, _ = await zdejmij_role_z_hierarchii(
      interaction.guild, pracownik, interaction.user
  )
  if not ok:
    await interaction.response.send_message(
        f"❌ Nie udało się zdjąć ról LSC dla {pracownik.mention} (brak roli z"
        " hierarchii lub brak uprawnień bota).",
        ephemeral=True,
    )
    return

  tresc = f"## LOTY\n{pracownik.mention}\n*Decyzja* <@&{ROL_PING_ZARZAD_ID}>"
  if powod and powod.strip():
    tresc += f"\n*Powód:* {powod.strip()}"

  await interaction.response.send_message(
      content=tresc,
      allowed_mentions=discord.AllowedMentions(
          users=True, roles=True, everyone=False
      ),
  )
  await wyslij_log_kadrowy(interaction.guild, content=tresc)


@bot.tree.command(
    name="loty",
    description="[Zarząd] Zdejmij rangi pracownicze LSC wielu osobom naraz (LOTY)",
)
@app_commands.describe(
    osoby="Wklej pingi lub ID osób, np. @osoba1 @osoba2 @osoba3",
    powod="Opcjonalny wspólny powód",
)
async def loty_cmd(
    interaction: discord.Interaction, osoby: str, powod: str | None = None
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może przeprowadzać loty.", ephemeral=True
    )
    return
  if not interaction.guild or not isinstance(interaction.user, discord.Member):
    return

  members = wyodrebnij_wielu_czlonkow(osoby, interaction.guild)
  if not members:
    await interaction.response.send_message(
        "❌ Nie rozpoznano żadnych osób. Wklej pingi `@osoba` lub ID.",
        ephemeral=True,
    )
    return

  wylatujacy: list[str] = []
  for m in members:
    ok, _ = await zdejmij_role_z_hierarchii(
        interaction.guild, m, interaction.user
    )
    if ok:
      wylatujacy.append(m.mention)

  pingi = wylatujacy if wylatujacy else wyodrebnij_pingi_lub_id(osoby)
  if not pingi:
    await interaction.response.send_message(
        "❌ Nie podano poprawnych osób.", ephemeral=True
    )
    return

  tresc = (
      f"## LOTY\n{' '.join(pingi)}\n*Decyzja* <@&{ROL_PING_ZARZAD_ID}>"
  )
  if powod and powod.strip():
    tresc += f"\n*Powód:* {powod.strip()}"

  await interaction.response.send_message(
      content=tresc,
      allowed_mentions=discord.AllowedMentions(
          users=True, roles=True, everyone=False
      ),
  )
  await wyslij_log_kadrowy(interaction.guild, content=tresc)


@bot.tree.command(
    name="podsumowanie",
    description=(
        "[Zarząd] Wygeneruj cotygodniowe podsumowanie AWANSE / DEGRADY / LOTY"
        " (bez zmiany ról)"
    ),
)
@app_commands.describe(
    awanse="Pingi lub ID osób awansowanych (opcjonalnie)",
    degrady="Pingi lub ID osób zdegradowanych (opcjonalnie)",
    loty="Pingi lub ID osób wylatujących z kadry (opcjonalnie)",
)
async def podsumowanie_cmd(
    interaction: discord.Interaction,
    awanse: str | None = None,
    degrady: str | None = None,
    loty: str | None = None,
):
  if not czy_zarzad(interaction.user):
    await interaction.response.send_message(
        "❌ Tylko **Zarząd LSC** może wysyłać podsumowania.", ephemeral=True
    )
    return

  awanse_lista = wyodrebnij_pingi_lub_id(awanse or "")
  degrady_lista = wyodrebnij_pingi_lub_id(degrady or "")
  loty_lista = wyodrebnij_pingi_lub_id(loty or "")

  if not (awanse_lista or degrady_lista or loty_lista):
    await interaction.response.send_message(
        "❌ Wpisz przynajmniej w jednym polu (`awanse`, `degrady` lub `loty`)"
        " pingi albo ID osób.",
        ephemeral=True,
    )
    return

  tresc = zbuduj_sekcje_podsumowania(
      awanse_lista, degrady_lista, loty_lista
  )
  await interaction.response.send_message(
      content=tresc,
      allowed_mentions=discord.AllowedMentions(
          users=True, roles=True, everyone=False
      ),
  )
  await wyslij_log_kadrowy(interaction.guild, content=tresc)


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
