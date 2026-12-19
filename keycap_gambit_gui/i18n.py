"""Strings of the desktop edition in the five UI languages (es, en, pt, fr, gl).

Reuse the game's own strings with ``t(key)`` (re-exported from ``keycap_gambit.i18n``). Only
strings that exist nowhere in the terminal edition go here, through ``tg(key, **kw)``.

Add keys freely; never remove or rename one somebody else may use. Each entry is a 5-tuple in
the order of ``UI_LANGS``: (es, en, pt, fr, gl). An empty string falls back to English.
"""

from __future__ import annotations

from keycap_gambit.i18n import NATIVE_NAMES, UI_LANGS, detect_lang, get_lang, set_lang, t

__all__ = ["t", "tg", "set_lang", "get_lang", "UI_LANGS", "NATIVE_NAMES", "detect_lang", "G"]

G: dict[str, tuple] = {
    # ------------------------------------------------------------ general
    "gui.tagline": ("Un roguelike de mecanografía con switches, gadgets y apuestas",
                    "A typing roguelike with switches, gadgets and bad bets",
                    "Um roguelike de digitação com switches, gadgets e apostas",
                    "Un roguelike de dactylo avec switches, gadgets et paris douteux",
                    "Un roguelike de mecanografía con switches, gadgets e apostas"),
    "gui.sticker": ("¡ahora con ventana!", "now with a window!", "agora com janela!",
                    "maintenant avec fenêtre !", "agora con xanela!"),
    "gui.soon": ("ESTA MESA AÚN NO ABRE", "THIS TABLE ISN'T OPEN YET", "ESTA MESA AINDA NÃO ABRIU",
                 "CETTE TABLE N'OUVRE PAS ENCORE", "ESTA MESA AÍNDA NON ABRE"),
    "gui.soon.d": ("El crupier todavía está limpiando las teclas. Vuelve en un rato.",
                   "The croupier is still wiping the keycaps. Come back in a bit.",
                   "O crupiê ainda está limpando as teclas. Volte daqui a pouco.",
                   "Le croupier nettoie encore les touches. Reviens dans un moment.",
                   "O crupier aínda está a limpar as teclas. Volve nun anaco."),
    "gui.lang.title": ("Elige tu idioma", "Choose your language", "Escolha seu idioma",
                       "Choisis ta langue", "Escolle o teu idioma"),
    "gui.lang.hint": ("←→ elegir · Enter aceptar", "←→ choose · Enter select", "←→ escolher · Enter aceitar",
                      "←→ choisir · Entrée valider", "←→ escoller · Enter aceptar"),
    "gui.press_any": ("pulsa cualquier tecla", "press any key", "pressione qualquer tecla",
                      "appuie sur une touche", "preme calquera tecla"),
    "gui.house": ("la casa siempre escribe", "the house always types", "a casa sempre digita",
                  "la maison tape toujours", "a casa sempre escribe"),
    # ------------------------------------------------------------ toasts
    "gui.fullscreen": ("Pantalla completa", "Fullscreen", "Tela cheia", "Plein écran", "Pantalla completa"),
    "gui.windowed": ("Ventana", "Windowed", "Janela", "Fenêtré", "Xanela"),
    "gui.soft": ("Sin aceleración gráfica: modo ligero", "No graphics acceleration: light mode",
                 "Sem aceleração gráfica: modo leve", "Pas d'accélération graphique : mode léger",
                 "Sen aceleración gráfica: modo lixeiro"),
    "gui.saved": ("Partida guardada", "Run saved", "Partida salva", "Partie sauvegardée", "Partida gardada"),
    # ------------------------------------------------------------ options (desktop only)
    "gui.opt.fullscreen": ("Pantalla completa", "Fullscreen", "Tela cheia", "Plein écran", "Pantalla completa"),
    "gui.opt.fx": ("Calidad de efectos", "Effects quality", "Qualidade dos efeitos", "Qualité des effets",
                   "Calidade dos efectos"),
    "gui.opt.fx.high": ("alta", "high", "alta", "haute", "alta"),
    "gui.opt.fx.low": ("baja", "low", "baixa", "basse", "baixa"),
    "gui.opt.crt": ("Efecto monitor viejo (CRT)", "Old monitor effect (CRT)", "Efeito monitor antigo (CRT)",
                    "Effet vieux moniteur (CRT)", "Efecto monitor vello (CRT)"),
    "gui.opt.shake": ("Temblor de pantalla", "Screen shake", "Tremor da tela", "Tremblement d'écran",
                      "Tremor da pantalla"),
    "gui.opt.renderer": ("Gráficos: {r}", "Graphics: {r}", "Gráficos: {r}", "Graphismes : {r}", "Gráficos: {r}"),
    "gui.renderer.gl": ("OpenGL con shaders", "OpenGL with shaders", "OpenGL com shaders", "OpenGL avec shaders",
                        "OpenGL con shaders"),
    "gui.renderer.soft": ("software (ligero)", "software (light)", "software (leve)", "logiciel (léger)",
                          "software (lixeiro)"),
}

_IDX = {lang: i for i, lang in enumerate(UI_LANGS)}


def tg(key: str, **kw) -> str:
    """A desktop-only string in the current language (falls back to the game's ``t``)."""
    entry = G.get(key)
    if entry is None:
        return t(key, **kw)
    i = _IDX.get(get_lang(), 1)
    text = (entry[i] if i < len(entry) else "") or entry[1]
    if kw:
        try:
            text = text.format(**kw)
        except (KeyError, IndexError, ValueError):
            pass
    return text
