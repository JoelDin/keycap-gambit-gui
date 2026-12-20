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
    "gui.gl_failed": ("El último arranque falló con OpenGL: modo ligero", "Last start failed with OpenGL: light mode",
                      "O último arranque falhou com OpenGL: modo leve",
                      "Le dernier lancement a échoué avec OpenGL : mode léger",
                      "O último arranque fallou con OpenGL: modo lixeiro"),
    "gui.table_open": ("la mesa está abierta", "the table is open", "a mesa está aberta", "la table est ouverte",
                       "a mesa está aberta"),
    "gui.saved": ("Partida guardada", "Run saved", "Partida salva", "Partie sauvegardée", "Partida gardada"),
    # ------------------------------------------------------------ options (desktop only)
    "gui.opt.fullscreen": ("Pantalla completa", "Fullscreen", "Tela cheia", "Plein écran", "Pantalla completa"),
    "gui.opt.fx": ("Calidad de efectos", "Effects quality", "Qualidade dos efeitos", "Qualité des effets",
                   "Calidade dos efectos"),
    "gui.opt.fx.high": ("alta", "high", "alta", "haute", "alta"),
    "gui.opt.fx.low": ("baja", "low", "baixa", "basse", "baixa"),
    "gui.opt.shaders": ("Shaders (OpenGL)", "Shaders (OpenGL)", "Shaders (OpenGL)", "Shaders (OpenGL)",
                        "Shaders (OpenGL)"),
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


# ------------------------------------------------------------------ typing school (school team)
G.update({
    "sc.lesson": ("LECCIÓN {n}", "LESSON {n}", "LIÇÃO {n}", "LEÇON {n}", "LECCIÓN {n}"),
    "sc.sec.home": ("FILA BASE", "HOME ROW", "LINHA BASE", "RANGÉE DE BASE", "FILA BASE"),
    "sc.sec.top": ("FILA DE ARRIBA", "TOP ROW", "LINHA DE CIMA", "RANGÉE DU HAUT", "FILA DE ARRIBA"),
    "sc.sec.bottom": ("FILA DE ABAJO", "BOTTOM ROW", "LINHA DE BAIXO", "RANGÉE DU BAS", "FILA DE ABAIXO"),
    "sc.sec.text": ("PALABRAS Y TEXTOS", "WORDS & TEXTS", "PALAVRAS E TEXTOS", "MOTS ET TEXTES",
                    "PALABRAS E TEXTOS"),
    "sc.new_keys": ("Teclas nuevas", "New keys", "Teclas novas", "Nouvelles touches", "Teclas novas"),
    "sc.best_none": ("Sin marca todavía: la mesa te espera.", "No record yet: the table is waiting.",
                     "Sem marca ainda: a mesa está esperando.", "Pas encore de record : la table t'attend.",
                     "Aínda sen marca: a mesa agárdate."),
    "sc.tip": ("Consejo de la casa", "House tip", "Dica da casa", "Conseil de la maison", "Consello da casa"),
    "sc.done": ("HECHO", "DONE", "FEITO", "FAIT", "FEITO"),
    "sc.btn.next": ("Siguiente lección", "Next lesson", "Próxima lição", "Leçon suivante", "Seguinte lección"),
    "sc.btn.retry": ("Repetir", "Retry", "Repetir", "Recommencer", "Repetir"),
    "sc.btn.course": ("Al curso", "To the course", "Ao curso", "Au cours", "Ao curso"),
    "sc.btn.again": ("Otra vez", "Again", "De novo", "Encore", "Outra vez"),
    "sc.btn.setup": ("Ajustes", "Settings", "Ajustes", "Réglages", "Axustes"),
    "sc.free.opts": ("Ajustes del modo", "Mode settings", "Ajustes do modo", "Réglages du mode", "Axustes do modo"),
    "sc.free.empty": ("Aquí irán tus últimos resultados.", "Your latest results will land here.",
                      "Seus últimos resultados aparecerão aqui.", "Tes derniers résultats arriveront ici.",
                      "Aquí irán os teus últimos resultados."),
    "sc.pb_up": ("+{d} ppm sobre tu récord anterior", "+{d} wpm over your previous best",
                 "+{d} ppm acima do recorde anterior", "+{d} mpm de plus que ton ancien record",
                 "+{d} ppm sobre o teu récord anterior"),
    "sc.pb_first": ("Primer récord en este modo", "First record in this mode", "Primeiro recorde neste modo",
                    "Premier record dans ce mode", "Primeiro récord neste modo"),
    "sc.not_valid": ("No cuenta para récords: mínimo 5 s y 50 % de precisión",
                     "Doesn't count for records: at least 5 s and 50 % accuracy",
                     "Não conta para recordes: mínimo 5 s e 50 % de precisão",
                     "Ne compte pas pour les records : au moins 5 s et 50 % de précision",
                     "Non conta para récords: mínimo 5 s e 50 % de precisión"),
    "sc.st.sub": ("El libro de cuentas de la casa", "The house ledger", "O livro de contas da casa",
                  "Le registre de la maison", "O libro de contas da casa"),
    "sc.st.table": ("En la mesa", "At the table", "Na mesa", "À la table", "Na mesa"),
    "sc.st.school": ("En la escuela", "At school", "Na escola", "À l'école", "Na escola"),
    "sc.st.lessons": ("Lecciones superadas", "Lessons passed", "Lições concluídas", "Leçons réussies",
                      "Leccións superadas"),
    "sc.st.stars": ("Estrellas del curso", "Course stars", "Estrelas do curso", "Étoiles du cours",
                    "Estrelas do curso"),
    "sc.st.tests": ("Tests guardados", "Tests on record", "Testes registrados", "Tests enregistrés",
                    "Probas gardadas"),
    "sc.st.pbs": ("Récords por modo", "Best by mode", "Recordes por modo", "Records par mode", "Récords por modo"),
    "sc.st.empty": ("Aún no hay tests: hoja en blanco.", "No tests yet: a blank page.",
                    "Nenhum teste ainda: folha em branco.", "Aucun test pour l'instant : page blanche.",
                    "Aínda non hai probas: folla en branco."),
    "sc.st.signed": ("firmado: el crupier", "signed: the croupier", "assinado: o crupiê", "signé : le croupier",
                     "asinado: o crupier"),
})

# ------------------------------------------------------------ run (roguelike scenes)
G.update({
    "run.resumed": ("Mano recuperada: el reloj sigue con tu próxima tecla",
                    "Hand restored: the clock runs again with your next key",
                    "Mão recuperada: o relógio volta a correr na sua próxima tecla",
                    "Main récupérée : le chrono repart à ta prochaine touche",
                    "Man recuperada: o reloxo segue coa túa próxima tecla"),
    "run.frozen": ("reloj parado", "clock stopped", "relógio parado", "chrono arrêté", "reloxo parado"),
    "run.sure": ("¿Seguro? Enter otra vez", "Sure? Enter again", "Certeza? Enter de novo", "Sûr ? Entrée encore",
                 "Seguro? Enter outra vez"),
    "run.combo": ("combo", "combo", "combo", "combo", "combo"),
    "run.hot.1": ("¡Calentando dedos!", "Warming up!", "Esquentando!", "Ça chauffe !", "Quentando os dedos!"),
    "run.hot.2": ("¡En llamas!", "On fire!", "Pegando fogo!", "En feu !", "En chamas!"),
    "run.hot.3": ("¡Imparable!", "Unstoppable!", "Imparável!", "Inarrêtable !", "Imparable!"),
    "run.nobs": ("sin retroceso", "no backspace", "sem apagar", "sans retour arrière", "sen retroceso"),
    "run.sudden": ("un fallo y fuera", "one slip and you're out", "um erro e fora", "une faute et dehors",
                   "un fallo e fóra"),
    "run.click_key": ("o haz clic en una tecla del teclado", "or click a key on the keyboard",
                      "ou clique numa tecla do teclado", "ou clique sur une touche du clavier",
                      "ou fai clic nunha tecla do teclado"),
    "run.install_on": ("Instalar en [{k}]", "Install on [{k}]", "Instalar em [{k}]", "Installer sur [{k}]",
                       "Instalar en [{k}]"),
    "run.not_letter": ("Solo letras: de la A a la Z y la Ñ", "Letters only: A to Z and Ñ",
                       "Só letras: de A a Z e Ñ", "Lettres seulement : de A à Z et Ñ", "Só letras: da A á Z e a Ñ"),
    "run.sell": ("Vender ${n}", "Sell ${n}", "Vender ${n}", "Vendre ${n}", "Vender ${n}"),
    "run.empty": ("hueco libre", "free slot", "espaço livre", "place libre", "oco libre"),
    "run.pause": ("Pausa", "Pause", "Pausa", "Pause", "Pausa"),
    "run.discard": ("Descartar", "Discard", "Descartar", "Défausser", "Descartar"),
    "run.perk": ("La casa te da", "House perk", "A casa te dá", "La maison t'offre", "A casa dáche"),
    "run.new_best": ("¡Tu mejor mano!", "Your best hand ever!", "Sua melhor mão!", "Ta meilleure main !",
                     "A túa mellor man!"),
    "run.time": ("tiempo", "time", "tempo", "temps", "tempo"),
    "run.words": ("palabras", "words", "palavras", "mots", "palabras"),
    "run.hand": ("Tu mano", "Your hand", "Sua mão", "Ta main", "A túa man"),
    "run.receipt": ("Recuento", "The count", "Contagem", "Décompte", "Reconto"),
    "run.left": ("faltan {n}", "{n} to go", "faltam {n}", "encore {n}", "faltan {n}"),
    "run.slot": ("Accesorios", "Gadgets", "Acessórios", "Accessoires", "Accesorios"),
    "run.typing_lang": ("Escribirás en: {lang}", "You'll type in: {lang}", "Você digitará em: {lang}",
                        "Tu taperas en : {lang}", "Escribirás en: {lang}"),
    "run.deal": ("Repartiendo", "Dealing", "Distribuindo", "Distribution", "Repartindo"),
})

# ------------------------------------------------------------ workshop (my keyboard, switches, options, how to play)
G.update({
    "ws.mat": ("montado a mano en el garito", "hand-built in the backroom", "montado à mão no fundo do bar",
               "monté à la main dans l'arrière-salle", "montado á man no garito"),
    "ws.run_switches": ("Así brillan los switches que instales en tus teclas", "This is how installed switches show on your keys",
                        "Assim brilham os switches que você instalar", "Voici comment brillent tes switches installés",
                        "Así brillan os switches que instales nas teclas"),
    "sw.kept": ("Ahora tus teclas suenan a {name}", "Your keys now sound like {name}", "Agora suas teclas soam como {name}",
                "Tes touches sonnent maintenant comme {name}", "Agora as túas teclas soan a {name}"),
    "sw.count": ("{n} grabaciones de verdad", "{n} real recordings", "{n} gravações de verdade",
                 "{n} vrais enregistrements", "{n} gravacións de verdade"),
    "gui.opt.sec.game": ("La partida", "The game", "O jogo", "Le jeu", "A partida"),
    "gui.opt.sec.window": ("La ventana", "The window", "A janela", "La fenêtre", "A xanela"),
    "ht.blinds": ("Ciegas y antes", "Blinds and antes", "Blinds e antes", "Blinds et antes", "Cegas e antes"),
    "ht.hand": ("Una mano", "A hand", "Uma mão", "Une main", "Unha man"),
    "ht.formula": ("fichas × multi × precisión²", "chips × mult × accuracy²", "fichas × multi × precisão²",
                   "jetons × multi × précision²", "fichas × multi × precisión²"),
    "ht.switches": ("Switches", "Switches", "Switches", "Switches", "Switches"),
    "ht.gadgets": ("Accesorios de escritorio", "Desk gadgets", "Acessórios de mesa", "Accessoires de bureau",
                   "Accesorios de escritorio"),
    "ht.gadgets.d": ("Funcionan solos, mano tras mano. Caben cinco en tu mesa: si quieres otro, vende alguno en la tienda.",
                     "They work on their own, hand after hand. Five fit on your desk: want another one? Sell one in the shop.",
                     "Funcionam sozinhos, mão após mão. Cabem cinco na mesa: quer outro? Venda algum na loja.",
                     "Ils agissent seuls, main après main. Cinq tiennent sur ton bureau : pour un autre, vends-en un à la boutique.",
                     "Funcionan sós, man tras man. Caben cinco na mesa: se queres outro, vende algún na tenda."),
    "ht.shop": ("Tienda y dinero", "Shop and money", "Loja e dinheiro", "Boutique et argent", "Tenda e diñeiro"),
    "ht.interest": ("+$1 por cada $5 que guardes (máx. $5)", "+$1 for every $5 you keep (max $5)",
                    "+$1 a cada $5 guardados (máx. $5)", "+1 $ par tranche de 5 $ gardés (max 5 $)",
                    "+$1 por cada $5 que gardes (máx. $5)"),
    "ht.bosses": ("Los jefes", "The bosses", "Os chefes", "Les boss", "Os xefes"),
    "ht.bosses.d": ("Cada ante acaba con un jefe que cambia las reglas. Lo ves venir desde la tienda: prepárate antes de sentarte a su mesa.",
                    "Every ante ends with a boss who changes the rules. You can see it coming from the shop: get ready before you sit at its table.",
                    "Cada ante termina com um chefe que muda as regras. Você o vê chegando da loja: prepare-se antes de sentar à mesa dele.",
                    "Chaque ante finit par un boss qui change les règles. Tu le vois venir depuis la boutique : prépare-toi avant de t'asseoir à sa table.",
                    "Cada ante remata cun xefe que cambia as regras. Velo vir dende a tenda: prepárate antes de sentar á súa mesa."),
    "ht.controls": ("Controles", "Controls", "Controles", "Commandes", "Controis"),
    "ht.school": ("Fuera de la mesa", "Away from the table", "Longe da mesa", "Loin de la table", "Fóra da mesa"),
    "ht.school.d": ("¿Sin prisa? La escuela no apuesta nada:", "In no hurry? The school bets nothing:",
                    "Sem pressa? A escola não aposta nada:", "Pas pressé ? L'école ne mise rien :",
                    "Sen présa? A escola non aposta nada:"),
    "ht.page": ("página {n} de {m}", "page {n} of {m}", "página {n} de {m}", "page {n} sur {m}", "páxina {n} de {m}"),
})
