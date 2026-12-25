"""GEO5 Pile Group: leva o caso, calcula e lê o relatório.

1. Sheeting Check: File > Import > GEO5 XML (camadas) e Edit > Copy data;
2. Pile Group: Edit > Paste data into new project (traz também a configuração Brasil);
3. na tela: Settings, Structure, Geometry, Material, Load, Soils, Water, Vertical springs e Hor. modulus;
4. Analysis e Dimensioning (molas) ou Vertical cap. e Settlement (solução analítica);
5. File > Print document em texto; o programa confere que o relatório tem os dados do caso."""
from __future__ import annotations

import math
import re
import time
from pathlib import Path

from pywinauto import win32functions
from pywinauto.base_wrapper import ElementNotVisible
from pywinauto.controls.hwndwrapper import HwndWrapper, InvalidWindowHandle

from .. import analitica
from ..molas import interp
from . import driver as G
from . import trava
from .perfil_xml import gerar_xml

QUADROS = {"Settings": 2, "Structure": 3, "Geometry": 4, "Material": 5, "Load": 6, "Water": 7, "Vertical springs": 8, "Hor. modulus": 9}      # molas
QUADROS_AN = {"Settings": 2, "Structure": 3, "Geometry": 4, "Material": 5, "Load": 6, "Soils": 8, "Water": 10}                                # analítica
FORMAS = {"retangular": 0, "circular": 1, "eliptica": 2, "poligonal": 3, "geral": 4}
KH = {"input": 0, "linear": 1, "constant": 2, "csn": 3, "vesic": 4, "matlock": 5}
CONTORNO = {"flutuante": 1, "apoiada": 2, "engastada": 3}


def _num(campo):
    try:
        return float(campo.parent().window_text().replace(".", "").replace(",", "."))
    except ValueError:
        return None


if not hasattr(HwndWrapper, "_descendentes"):
    HwndWrapper._descendentes = HwndWrapper.descendants

    def _com_repeticao(self, **k):
        """O GEO5 recria controles a toda hora; se um some no meio da leitura, lê de novo."""
        for _ in range(12):
            try:
                return self._descendentes(**k)
            except InvalidWindowHandle:
                time.sleep(0.25)
        return self._descendentes(**k)
    HwndWrapper.descendants = _com_repeticao

if not hasattr(win32functions, "_ocioso"):
    win32functions._ocioso = win32functions.WaitGuiThreadIdle

    def _com_paciencia(handle):
        """Com o PC ocupado o GEO5 passa segundos sem responder: espera até um minuto antes de desistir."""
        t0 = time.time()
        while True:
            try:
                return win32functions._ocioso(handle)
            except RuntimeError:
                if time.time() - t0 > 60:
                    raise
                time.sleep(1)
    win32functions.WaitGuiThreadIdle = _com_paciencia


class Tela:
    def __init__(self, g, molas):
        self.g, self.menu = g, QUADROS if molas else QUADROS_AN

    # -------------------------------------------------------------- busca
    def _ctrl(self, classe, w=None, ativos=False):
        for k in range(6):
            try:
                cs = [c for c in (w or self.g.main).descendants() if c.class_name() == classe and c.is_visible() and (c.is_enabled() or not ativos)]
                return sorted(cs, key=lambda c: (c.rectangle().top, c.rectangle().left))
            except InvalidWindowHandle:
                time.sleep(0.4)
        raise G.ErroGeo5("A tela do Pile Group mudou durante a leitura")

    def campos(self, w=None, ativos=True):
        return self._ctrl("TEnvTextInputControl", w, ativos)

    @staticmethod
    def _casa(t, texto):
        return t == "OK" if texto == "OK" else t.startswith(texto)          # há também os botões "OK +"

    def botao(self, texto, w=None):
        for k in range(4):
            try:
                for c in (w or self.g.main).descendants():
                    if c.is_visible() and c.class_name() in ("TEnvButton", "TEnvRadioButton", "TEnvCheckBox") and self._casa(c.window_text().replace("&", "").strip(), texto):
                        return c
                return None
            except InvalidWindowHandle:
                time.sleep(0.4)

    def dialogo(self, espera=0.0):
        t0 = time.time()
        while True:
            for w in self.g.janelas():
                try:
                    if w.is_visible() and w.handle != self.g.main.handle and w.class_name() not in ("TApplication", "#32768"):
                        return w
                except InvalidWindowHandle:
                    pass
            if time.time() - t0 >= espera:
                return None
            time.sleep(0.2)

    def erro(self):
        """Transforma a mensagem de erro do GEO5 em exceção."""
        w = self.dialogo()
        if w is None or w.class_name() != "TMsgBox":
            return
        txt = " ".join(c.window_text() for c in w.descendants() if c.window_text().strip("& ") not in ("", "OK")).strip()
        self.g._responder(w, ("OK",))
        raise G.ErroGeo5("O GEO5 recusou: " + (txt[:300] or "dado inválido (veja o print geo5_erro)"))

    # -------------------------------------------------------------- ações
    def quadro(self, nome, analise=None, foto=None):
        menu, k = ("%i", self.menu[nome]) if analise is None else ("%a", analise)
        if not self.g._menu([menu], self.g._popup_aberto):
            raise G.ErroGeo5(f"O menu do quadro {nome} não abriu")
        self.g.main.type_keys("{DOWN}" * k + "{ENTER}", set_foreground=True)
        t0 = time.time()
        while time.time() - t0 < 15:
            time.sleep(0.4)
            if (w := self.dialogo()) is not None and w.class_name() == "TMsgBox":
                if foto:
                    foto("erro", w)
                self.erro()
            if self._aberto(nome):
                time.sleep(0.4)
                return
        raise G.ErroGeo5(f"O quadro {nome} do Pile Group não abriu")

    def _aberto(self, nome):
        """O título do quadro nem sempre existe como janela; nesses casos vale um controle que só ele tem."""
        try:
            if nome == "Settings":
                return self.botao("Settings") is not None and len(self._ctrl("TEnvDropDown")) >= 2
            if nome in ("Vertical cap", "Settlement"):
                return self.botao("In detail") is not None
            if nome == "Analysis":
                return self.botao("Analysis") is not None and self.botao("In detail") is not None
            titulo = {"Water": "GWT"}.get(nome, nome)
            return any(c.class_name().startswith("TSubForm") and c.is_visible() and c.window_text().strip().startswith(titulo) for c in self.g.main.descendants())
        except InvalidWindowHandle:
            return False

    def lista(self, k, item, w=None):
        """Escolhe o item da lista. Ela não informa o texto, então a imagem confere cada passo da tecla."""
        def foto():
            """Imagem da lista depois que ela parou de mudar."""
            ant = None
            for _ in range(25):
                try:
                    im = self._ctrl("TEnvDropDown", w)[k].capture_as_image().tobytes()
                except (IndexError, ElementNotVisible, InvalidWindowHandle):
                    im = None
                if im is not None and im == ant:
                    return im
                ant = im
                time.sleep(0.35)
            raise G.ErroGeo5("Uma lista do GEO5 não se estabilizou")

        def tecla(q):
            d = self._ctrl("TEnvDropDown", w)[k]
            d.set_focus()
            time.sleep(0.15)
            d.type_keys(q, set_foreground=False)
            time.sleep(0.4)
        tecla("{HOME}")
        foto()
        tecla("{HOME}")
        antes = foto()
        for _ in range(item):
            for _ in range(3):
                tecla("{DOWN}")
                t0, agora = time.time(), foto()
                while agora == antes and time.time() - t0 < 4:
                    agora = foto()
                if agora != antes:
                    break
            else:
                raise G.ErroGeo5("Uma lista do GEO5 não aceitou a escolha")
            antes = agora
        time.sleep(0.3)

    def digitar(self, campo, v, casas=2):
        """Digita e relê a caixa: com o PC ocupado o GEO5 perde teclas."""
        x, recusa = None, None
        for k in range(5):
            espera = 0.3 * (k + 1)
            campo.click()
            time.sleep(0.12 * (k + 1))
            campo.type_keys("{HOME}+{END}{DEL}^a{BACKSPACE}" + (f"{v:.{casas}f}".replace(".", ",") if not isinstance(v, int) else str(v)) + "{TAB}", set_foreground=True)
            time.sleep(espera)
            try:                                 # a recusa pode vir de uma tecla perdida: só vale se persistir
                self.erro()
                recusa = None
            except G.ErroGeo5 as e:
                recusa = e
                time.sleep(0.3)
            x = _num(campo)
            if recusa is None and self._perto(x, v, casas):
                return
        raise recusa or G.ErroGeo5(f"O GEO5 ficou com {x} num campo em que o app digitou {v}")

    @staticmethod
    def _perto(x, v, casas=2):
        return x is not None and abs(x - v) <= 0.501 * 10 ** -casas

    def preencher_campos(self, pares):
        """Preenche vários campos ligados entre si e relê todos no fim, porque um pode ser recusado com a medida antiga do outro."""
        for volta in range(4):
            recusa = None
            for campo, v in pares:
                if volta and self._perto(_num(campo), v):
                    continue
                try:
                    self.digitar(campo, v)
                except G.ErroGeo5 as e:
                    recusa = e
            time.sleep(0.4)
            try:
                self.erro()
            except G.ErroGeo5 as e:
                recusa = recusa or e
            if recusa is None and all(self._perto(_num(campo), v) for campo, v in pares):
                return
        raise recusa or G.ErroGeo5("O GEO5 não guardou todas as medidas digitadas: " + "; ".join(f"{_num(c)} no lugar de {v}" for c, v in pares if not self._perto(_num(c), v)))

    def digitar_texto(self, campo, v):
        campo.click()
        campo.type_keys("{HOME}+{END}{DEL}" + G._escapar(v) + "{TAB}", set_foreground=True)
        time.sleep(0.3)

    def opcao(self, texto, grupo, w):
        """Marca um botão de opção e confere: o marcado é o que tem mais tinta no círculo."""
        def tinta(b):
            im = b.capture_as_image().convert("L")
            im = im.crop((0, 0, min(16, im.width), im.height))
            return sum(1 for p in im.getdata() if p < 130)
        ts = {}
        for _ in range(6):
            self.botao(texto, w).click()
            time.sleep(0.5)
            ts = {g: tinta(self.botao(g, w)) for g in grupo}
            if all(ts[texto] > ts[g] for g in grupo if g != texto):
                return
        raise G.ErroGeo5(f"O GEO5 não aceitou a opção {texto} {ts}")

    def marcar(self, texto, sim, w=None):
        """Marca ou desmarca a caixa e confere pela imagem do quadradinho (e pelo estado que o Windows informa, quando informa)."""
        import win32gui

        def marcada(b):
            im = b.capture_as_image().convert("L")
            m = im.height // 2
            tinta = sum(1 for p in im.crop((3, m - 4, 11, m + 4)).getdata() if p < 170)
            return tinta > 6 or bool(win32gui.SendMessage(b.handle, 0xF0, 0, 0))
        for k in range(6):
            b = self.botao(texto, w)
            if b is None:
                raise G.ErroGeo5(f"Não achei a opção {texto} no Pile Group")
            if not b.is_enabled():
                time.sleep(0.6)
                continue
            if marcada(b) == bool(sim):
                return
            (b.click_input if k % 2 else b.click)()
            time.sleep(0.7)
        raise G.ErroGeo5(f"O GEO5 não aceitou a opção {texto}")

    def adicionar(self, linhas, titulo):
        """Botão Add do quadro e uma linha de valores por vez no diálogo, que continua aberto."""
        self.botao("Add").click()
        for vals in linhas:
            w = self.dialogo(8)
            if w is None:
                raise G.ErroGeo5(f"A janela {titulo} não abriu")
            time.sleep(0.4)
            for campo, v in zip(self.campos(w), vals):
                self.digitar(campo, v)
            self.botao("Add", w).click()
            time.sleep(0.7)
            self.erro()
        self.fechar_dialogo()

    def fechar_dialogo(self):
        for _ in range(5):
            w = self.dialogo()
            if w is None:
                return
            (self.botao("Cancel", w) or self.botao("Close", w) or self.botao("OK", w)).click()
            time.sleep(0.7)


# ------------------------------------------------------------------ quadros
def ajustes(t, c):
    t.quadro("Settings")
    if c["analise"] == "molas":
        m = c["molas"]
        t.lista(0, 0)
        t.lista(1, CONTORNO[m["contorno"]])
        t.lista(2, 0 if m["ligacao"] == "fixed" else 1)
        t.lista(3, KH["input"])                 # o app já calculou kh por profundidade
    else:
        t.lista(0, 1)
        t.lista(1, 1 if c["analise"] == "nao_coesivo" else 0)


def estrutura(t, c):
    e = c["estrutura"]
    t.quadro("Structure")
    bs = [b for b in t._ctrl("TEnvButton") if not b.window_text() and b.rectangle().width() == 56]
    sorted(bs, key=lambda b: b.rectangle().left)[FORMAS[e["forma"]]].click()
    time.sleep(1)
    if e["forma"] == "retangular":
        cs = t.campos()
        esq = min(x.rectangle().left for x in cs)
        col = [[x for x in cs if (x.rectangle().left - esq < 30) == k] for k in (True, False)]
        pares = list(zip(col[0], ("bx", "by", "nx", "ny"))) + list(zip(col[1], ("d", "sx", "sy")))
        t.preencher_campos([(campo, e[k]) for campo, k in pares])
        return
    ordem = {"circular": ("r", "n", "d", "o"), "eliptica": ("a", "b", "n", "d", "o"), "poligonal": ("n1", "h", "n", "d", "o"), "geral": ("d", "o")}[e["forma"]]
    t.preencher_campos([(campo, e[k]) for campo, k in zip(t.campos(), ordem)])
    if e["forma"] == "geral":
        t.adicionar(e["estacas"], "das estacas")
    else:
        t.marcar("Consider the pile in", e["centro"])


def geometria(t, c):
    g = c["geometria"]
    t.quadro("Geometry")
    t.preencher_campos([(campo, g[k]) for campo, k in zip(t.campos(), ("hz", "h", "t", "l"))])


def _celulas(t, w, valores):
    """Células de valor do Editor of material: (tabela, linha, valor)."""
    for g, lin, v in valores:
        texto = f"{v:.2f}".replace(".", ",")
        for k in range(8):
            gs = t._ctrl("TEnvDataGrid", w)
            if len(gs) <= g:
                time.sleep(0.4)
                continue
            try:
                gs[g].click_input(coords=(360, 10 + 19 * lin))
                time.sleep(0.3)
                gs[g].type_keys("{HOME}+{END}{DEL}" + texto + "{ENTER}", set_foreground=False)   # o clique abre a célula com o cursor no meio do número
            except ElementNotVisible:
                time.sleep(0.4)
                continue
            time.sleep(0.5)
            t.erro()
            break


def material(t, c):
    m, a = c["material"], c["armadura"]
    t.quadro("Material")
    t.digitar(t.campos()[0], m["gama"])
    fctm = 0.3 * m["fck"] ** (2 / 3) if m["fck"] <= 50 else 2.12 * math.log(1 + 0.11 * m["fck"])
    dados = [[(0, 0, m["fck"]), (0, 1, fctm), (1, 0, m["Ecm"]), (1, 1, m["G"])], [(0, 0, a["fyk"])], [(0, 0, a["fywk"])]]
    for k, vals in enumerate(dados):
        if k and abs(vals[0][2] - 500) < 1e-9:      # CA-50 já vem na configuração Brasil
            continue
        bs = sorted((b for b in t._ctrl("TEnvButton") if b.window_text().replace("&", "").startswith("User def")), key=lambda b: b.rectangle().left)
        bs[k].click()
        w = t.dialogo(8)
        if w is None:
            raise G.ErroGeo5("O Editor of material não abriu")
        time.sleep(0.5)
        nome = f"C{m['fck']:g}" if k == 0 else f"CA-{vals[0][2] / 10:g}"
        t.digitar_texto(t.campos(w)[0], nome)
        _celulas(t, w, vals)
        t.botao("OK", w).click()
        time.sleep(0.8)
        t.erro()


def pontos(tab, l):
    """Tabela profundidade x módulo com 2 casas, começando em 0 e sem profundidade repetida."""
    out = []
    for z, v in tab:
        z = round(min(z, l), 2)
        if out and z - out[-1][0] < 0.005:
            if len(out) > 1 and out[-1][0] - 0.01 > out[-2][0] and abs(out[-1][1] - v) > 1e-9:
                out[-1] = (round(z - 0.01, 2), out[-1][1])
            else:
                out.pop()
        out.append((z, v / 1000))
    if out[0][0] > 0:
        out.insert(0, (0.0, out[0][1]))
    return out


def tabela(t, nome, tab, c):
    pts = pontos(tab, c["geometria"]["l"])
    if len(pts) == 1:
        pts.append((c["geometria"]["l"], pts[0][1]))
    def linha(teclas):
        gr = t._ctrl("TEnvSelectionGrid")[0]
        gr.set_focus()
        gr.type_keys(teclas, set_foreground=True)
        time.sleep(0.6)
        b = t.botao("Edit No")
        return (b, int(re.sub(r"\D", "", b.window_text()) or 0)) if b is not None else (None, 0)
    _, n = linha("{END}")
    for k in range(n):                          # linhas que o quadro já traz (profundidade 0 e a da ponta)
        ed, i = linha("{HOME}" + "{DOWN}" * k)
        if i != k + 1:
            raise G.ErroGeo5(f"Não consegui escolher a linha {k + 1} do quadro {nome}")
        ed.click()
        w = t.dialogo(8)
        if w is None:
            raise G.ErroGeo5(f"A janela New value do quadro {nome} não abriu")
        time.sleep(0.4)
        cs = t.campos(w, False)
        z, atual = (_num(cs[0]) if len(cs) > 1 and k else 0.0), _num(cs[-1])
        v = interp(pts, z)
        if atual is None or abs(atual - v) > 0.005:
            t.digitar(cs[-1], v)
            t.botao("OK", w).click()
            time.sleep(0.7)
            t.erro()
        else:                                   # sem mudança o GEO5 deixa o OK apagado
            t.fechar_dialogo()
        pts = [q for q in pts if abs(q[0] - z) > 0.005]
    if pts:
        t.adicionar(pts, f"New value do quadro {nome}")


def cargas(t, c):
    t.quadro("Load")
    t.botao("Add").click()
    for q in c["cargas"]:
        w = t.dialogo(8)
        if w is None:
            raise G.ErroGeo5("A janela New load não abriu")
        time.sleep(0.5)
        for campo, k in zip(t.campos(w)[1:], ("N", "Mx", "My", "Hx", "Hy", "Mz")):
            t.digitar(campo, q[k])
        t.opcao(q["tipo"], ("design", "service"), w)
        t.botao("Add", w).click()
        time.sleep(0.8)
        t.erro()
    t.fechar_dialogo()
    t.marcar("Consider the self weight", c["peso_estaca"])


def campos_solo(t, w):
    """Campos numéricos da coluna esquerda da janela do solo, sem o nome e sem o painel de desenho."""
    x0 = w.rectangle().left
    return [x for x in t.campos(w) if x.rectangle().left < x0 + 440 and x.rectangle().width() < 150]


def abrir_solo(t, k):
    for _ in range(4):
        t.quadro("Soils")
        gr = t._ctrl("TEnvSelectionGrid")[0]
        gr.set_focus()
        gr.type_keys("{HOME}" + "{DOWN}" * k, set_foreground=True)
        time.sleep(0.6)
        barra = [x for x in t._ctrl("TEnvToolScroller") if x.rectangle().height() < 30]
        barra[0].click(coords=(180, 11))        # "Edit No. k": botão sem janela própria
        t0 = time.time()
        while time.time() - t0 < 10:
            w = t.dialogo()
            if w is not None and len(campos_solo(t, w)) > 3:
                time.sleep(0.4)
                return w
            time.sleep(0.3)
    raise G.ErroGeo5("A janela do solo não abriu no Pile Group")


def solos(t, c):
    for k, cm in enumerate(c["camadas"]):
        w = abrir_solo(t, k)
        if c["analise"] == "coesivo":
            vals = [cm["gamma"], cm["cu"], cm["nu"]]
        elif cm["tipo"] == "coesivo":
            t.lista(0, 1, w)
            vals = [cm["gamma"], cm["cu"], cm["alfa"]]
        else:
            vals = [cm["gamma"], cm["phi"], cm["delta"], cm["K"], cm["nu"]]
        for i, v in enumerate(vals):
            t.digitar(campos_solo(t, w)[i], v)
        next(b for b in w.descendants() if b.window_text().replace("&", "") == "OK").click()
        time.sleep(1)
        t.erro()


def preencher(g, c):
    t = Tela(g, c["analise"] == "molas")
    ajustes(t, c)
    estrutura(t, c)
    geometria(t, c)
    material(t, c)
    cargas(t, c)
    if c["analise"] != "molas":
        solos(t, c)
    if c["NA"] is not None:
        t.quadro("Water")
        t.marcar("Ground water", True)
        t.digitar(t.campos()[0], c["NA"])
    if c["analise"] == "molas":
        m = c["molas"]
        if m["contorno"] == "flutuante":
            t.quadro("Vertical springs")
            t.digitar(t.campos()[0], m["kp"])
            tabela(t, "Vertical springs", m["kv_tab"] or [(0, 0)], c)
        t.quadro("Hor. modulus")
        tabela(t, "Hor. modulus", m["kh_tab"], c)
    return t


def analisar(t, c, foto):
    if c["analise"] == "molas":
        t.quadro("Analysis", 2, foto)
        t.botao("Analysis").click()
        t0 = time.time()
        while time.time() - t0 < 60:
            time.sleep(1)
            t.erro()
            if len(t._ctrl("TEnvDropDown")) > 1 and t._ctrl("TEnvDropDown")[0].is_enabled():
                break
        else:
            raise G.ErroGeo5("O GEO5 não terminou a análise das molas")
        foto("resultado")
        a = c["armadura"]
        t.quadro("Dimensioning", 3, foto)
        t.marcar("Pile reinforcement", True)
        t.marcar("Shear reinforcement", True)
        cs = t.campos()
        esq = min(x.rectangle().left for x in cs)
        col = [[x for x in cs if (x.rectangle().left - esq < 60) == k] for k in (True, False)]
        for campo, v, casas in zip(col[0], (int(a["n"]), a["cob"], a["fi"]), (0, 1, 1)):
            t.digitar(campo, v, casas)
        for campo, v in zip(col[1], (a["fi_t"], a["s_t"])):
            t.digitar(campo, v, 1)
        foto("dimensionamento")
        return
    t.quadro("Vertical cap", 1, foto)
    cap = c["capacidade"]
    if c["analise"] == "nao_coesivo":
        t.digitar(t.campos()[0], cap["kdc"])
        fator_da_ponta(t, c)
    foto("capacidade")
    t.quadro("Settlement", 2, foto)
    if c["analise"] == "nao_coesivo":
        for _ in range(4):                      # às vezes o quadro abre com o resultado por cima da tabela; reabrir arruma
            gr = t._ctrl("TEnvDataGrid")
            if gr and gr[0].rectangle().height() > 60:
                break
            t.quadro("Vertical cap", 1, foto)
            t.quadro("Settlement", 2, foto)
            time.sleep(1)
        else:
            raise G.ErroGeo5("A tabela Modulus Es do quadro Settlement não apareceu")
        for i, cm in enumerate(trechos(c)):
            gr = t._ctrl("TEnvDataGrid")[0]
            gr.click_input(coords=(100, 48 + 19 * i))
            time.sleep(0.4)
            gr.type_keys("{HOME}+{END}{DEL}" + f"{cm['Es']:.2f}".replace(".", ",") + "{ENTER}", set_foreground=False)
            time.sleep(0.6)
            t.erro()
        t.digitar(t.campos()[0], cap["slim"], 1)
    foto("resultado")


def fator_da_ponta(t, c):
    """Coefficient Nq e Coefficient Nc como input, com os valores do app."""
    base = next(cm for cm in c["camadas"] if cm["z_base"] > c["geometria"]["z_ponta"] + 1e-9)
    nq = analitica.nq(c, base) if base["tipo"] != "coesivo" else None
    for lista, v in ((1, nq), (2, c["capacidade"]["Nc"] if nq is None else None)):
        if v is None:
            continue
        t.lista(lista, 0)
        n0 = len(t.campos())
        t.lista(lista, 1)
        time.sleep(0.6)
        n1 = len(t.campos())
        if n0 > n1:                            # a opção input é a que mostra o campo do valor
            t.lista(lista, 0)
        elif n0 == n1:
            raise G.ErroGeo5("O campo do coeficiente de capacidade da ponta não apareceu no quadro Vertical cap.")
        t.digitar(t.campos()[1], v)


def trechos(c):
    g = c["geometria"]
    return [cm for cm in c["camadas"] if min(cm["z_base"], g["z_ponta"]) - max(cm["z_topo"], g["hz"]) > 1e-9]


def rodar(c, destino, pasta_exe=None, log=print):
    if c.get("recusa_geo5"):
        raise G.ErroGeo5(c["recusa_geo5"] + ". O GEO5 não aceita esse grupo; use só o cálculo manual ou mude o espaçamento")
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    xml = gerar_xml(c, destino / "perfil_entrada.xml")
    pasta = {"pasta": pasta_exe} if pasta_exe else {}
    with trava.usar(log):
        sc = G.Geo5("sheeting_check", log=log, **pasta)
        try:
            sc.abrir()
            sc.importar_xml(xml)
            sc.copiar_dados()
        finally:
            sc.fechar()
        g = G.Geo5("pile_group", log=log, **pasta)
        fotos = {}

        def foto(nome, w=None):
            try:
                from .foto import foto as tirar
                arq = destino / f"geo5_{nome}.png"
                im = tirar((w or g.main).handle)
                im.crop((8, 8, im.width - 8, im.height - 8)).save(arq)
                fotos[nome] = str(arq)
            except Exception as e:  # noqa: BLE001
                log(f"  (print {nome} não saiu: {e})")
        try:
            g.abrir()
            g.colar_dados_novo()
            log("Preenchendo o Pile Group")
            t = preencher(g, c)
            t.quadro("Structure")
            foto("estrutura")
            analisar(t, c, foto)
            arq = g.exportar_relatorio(destino / "pile_group_relatorio.txt")
            try:
                g.salvar_como(destino / "pile_group.gsp")
            except Exception as e:  # noqa: BLE001
                log(f"  (projeto do Pile Group não salvo: {e})")
        except Exception:
            foto("erro")
            raise
        finally:
            g.fechar()
    txt = G.ler_relatorio(arq)
    r = ler_relatorio(txt)
    r["fotos"], r["relatorio"] = fotos, str(arq)
    conferir_entrada(c, r)
    return r


# ------------------------------------------------------------------ relatório
def _f(x):
    x = x.strip()
    return float(x.replace(".", "").replace(",", ".") if "," in x else x)


def _v(rot, txt):
    m = re.search(rot + r"[^\n=]*=\s*(-?[\d.,]+(?:E[-+]\d+)?)", txt)
    return _f(m.group(1)) if m else None


def _linhas(txt, ini, n):
    """Linhas numéricas com n colunas depois do título."""
    k = txt.find(ini)
    out = []
    for ln in txt[k:].splitlines()[1:] if k >= 0 else []:
        p = [x.strip() for x in ln.split("\t") if x.strip()]
        try:
            v = [_f(x) for x in p]
        except ValueError:
            if out:
                break
            continue
        if len(v) == n:
            out.append(v)
        elif out and v:
            break
    return out


def ler_relatorio(txt):
    r = {k: _v(rot, txt) for k, rot in {
        "Rs": r"\nPile skin bearing capacity", "Rb": r"\nPile base bearing capacity", "Rc1": r"\nVertical bearing capacity of single pile", "Rg": r"\nVertical bearing capacity of pile group\s+Rg",
        "Vd": r"\nMaximum vertical force", "FS": r"\nSafety factor(?= =)", "cus": r"\nAverage undrained shear strength", "Ncg": r"\nCohesion group bearing", "gf": r"\nGroup settlement factor",
        "Ryu": r"\nLoad at the onset", "sy": r"\nThe settlement for the force", "Rlim": r"\nTotal resistance", "prof": r"\nThe depth of substitute", "h": r"\nDepth of influence zone",
        "s": r"\nSettlement of pile group", "tracao": r"\nMaximum tensile force", "recalque": r"\nMax\. settlement", "horizontal": r"\nMaximum horizontal displacement", "rotacao": r"\nMax\. rotation",
        "rho": r"\nReinforcement ratio ρ", "NRd": r"NRd", "MRd": r"MRd", "VRd": r"VRd", "hz": r"\nDepth from ground surface", "l": r"\nLength of piles", "d": r"\nPile diameter\s+d",
        "t": r"\nThickness of pile cap", "gama": r"\nUnit weight γ", "fck": r"\nCylinder compressive", "Ecm": r"\nElasticity modulus", "SF": r"SFcp"}.items()}
    r["solos"] = []
    m = re.search(r"Geological profile and assigned soils(.*?)\n(?:Load|Ground|Water|Global)", txt, re.S)
    if m:
        r["solos"] = [p[3].strip() for p in (ln.split("\t") for ln in m.group(1).splitlines()) if len(p) > 3 and p[0].strip().isdigit()]
    r["kh"], r["kv"] = _linhas(txt, "\nHorizontal modulus of subsoil reaction", 2), _linhas(txt, "\nShear modulus of subsoil reaction", 2)
    r["Es"] = [_f(m) for m in re.findall(r"\n\d+\t[\d,]+\t[\d,]+\t([\d,]+)(?=\s)", txt[txt.find("Analysis of load settlement curve - input"):])] if "Analysis of load settlement curve - input" in txt else []
    r["cargas"] = [[_f(x) for x in p[-6:]] for p in ([x.strip() for x in ln.split("\t") if x.strip()] for ln in txt.splitlines()) if len(p) >= 9 and p[0].isdigit() and p[-7] in ("Design", "Service")]
    n = r"(-?[\d.,]+)"
    r["estacas"] = [[_f(x) for x in m] for m in re.findall(rf"\npile [\d \-]+\t{n}\t{n}\t{n}\t{n}\t{n}\t{n}", txt)]
    if "Coordinates of piles" in txt and "Direction" in txt:       # forma geral: a tabela de esforços sai com o y trocado
        r["estacas"] = [[x, -y, *resto] for x, y, *resto in r["estacas"]]
    return r


def conferir_entrada(c, r):
    """O relatório tem de ser do caso: geometria, cargas, solos e módulos (tecla perdida não passa despercebida)."""
    g, ruim = c["geometria"], []
    for k, v in (("hz", g["hz"]), ("l", g["l"]), ("t", g["t"]), ("d", c["estrutura"]["d"]), ("gama", c["material"]["gama"]), ("fck", c["material"]["fck"]), ("Ecm", c["material"]["Ecm"])):
        if r[k] is None or abs(r[k] - v) > 0.006:
            ruim.append(f"{k} = {r[k]} no lugar de {v:g}")
    q = [[q[k] for k in ("N", "Mx", "My", "Hx", "Hy", "Mz")] for q in c["cargas"]]
    if len(q) != len(r["cargas"]) or any(abs(a - b) > 0.006 for x, y in zip(q, r["cargas"]) for a, b in zip(x, y)):
        ruim.append(f"cargas {r['cargas']}")
    if c["analise"] == "molas":
        for k, ativo in (("kh", True), ("kv", c["molas"]["contorno"] == "flutuante")):
            pts = pontos(c["molas"][k + "_tab"] or [(0, 0)], g["l"]) if ativo else []
            pts = pts + [(g["l"], pts[0][1])] if len(pts) == 1 else pts
            if ativo and (len(pts) != len(r[k]) or any(abs(a - b) > 0.0101 for x, y in zip(pts, r[k]) for a, b in zip(x, y))):
                ruim.append(f"{k} {r[k]}")
        e = c["planta"]["estacas"]
        if len(e) != len(r["estacas"]) or any(min(abs(x["x"] - y[0]) + abs(x["y"] - y[1]) for y in r["estacas"]) > 0.03 for x in e):
            ruim.append("locação das estacas")
    else:
        if r["solos"] != [cm["nome"] for cm in c["camadas"]]:
            ruim.append(f"solos {r['solos']}")
        if c["analise"] == "nao_coesivo" and [round(cm["Es"], 2) for cm in trechos(c)] != r["Es"]:
            ruim.append(f"Es {r['Es']}")
    if ruim:
        raise G.ErroGeo5("O Pile Group não recebeu os dados do caso (" + "; ".join(ruim) + "). Rode de novo sem usar o teclado e o mouse.")
