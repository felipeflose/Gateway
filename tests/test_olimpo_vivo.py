"""Olimpo Vivo (docs/specs/olimpo-vivo): tokens, menu em áreas, assets e tela Conversar."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from gateway import panteao, semideuses

RAIZ = Path(__file__).resolve().parent.parent
P = (RAIZ / "gateway/panel.html").read_text(encoding="utf-8")
D = RAIZ / "gateway/static/olimpo"
CSS = (D / "olimpo_vivo.css").read_text(encoding="utf-8")
JS = (D / "olimpo_vivo.js").read_text(encoding="utf-8")


def _agentes():
    cores = {k: v["cor"] for k, v in panteao.PANTEAO.items()}
    cores.update({a: semideuses.info_semideus(a)["cor"] for a in semideuses.ORDEM_SEMIDEUSES})
    return cores


def test_cor_de_cada_agente_e_a_do_sistema():
    assert dict(re.findall(r"--ag-([\w-]+):(#[0-9a-f]{6})", CSS)) == _agentes()


def test_todo_guardiao_e_semideus_tem_rosto():
    bloco = JS.split("const ROSTOS = new Set([", 1)[1].split("]);", 1)[0]
    assert set(re.findall(r'"([\w-]+)"', bloco)) == set(_agentes())
    for a in _agentes():
        assert (D / "rosto" / f"{a}.jpg").is_file() and (D / "cena" / f"{a}.jpg").is_file()


def test_toda_aba_esta_em_exatamente_uma_area_do_menu():
    abas = re.findall(r'\["([\w-]+)","', P.split("const TABS=[", 1)[1].split("]];", 1)[0])
    bloco = JS.split("const AREAS = [", 1)[1].split("\n  ];", 1)[0]
    nas_areas = [k for lista in re.findall(r', \[([^\]]*)\]\]', bloco) for k in re.findall(r'"([\w-]+)"', lista)]
    assert sorted([*nas_areas, "conversar"]) == sorted(abas)


def test_painel_carrega_a_fundacao_e_fixa_o_claro():
    assert 'data-theme="light"' in P and "family=Cinzel" in P and "innerHTML=menuOlimpo(TABS)" in P
    assert P.index("</style>") < P.index("/static/olimpo/olimpo_vivo.css")
    assert "--bg:#F8F5EE" in CSS and "conversar:v=>window.VIEW_CONVERSAR(v)" in P


def test_assets_citados_no_css_existem():
    for caminho in re.findall(r'url\("/static/([^"]+)"\)', CSS):
        assert (RAIZ / "gateway/static" / caminho).is_file()


def test_aba_lenta_nao_escreve_por_cima_da_aba_aberta():
    corpo = P.split("async function render(silent){", 1)[1].split("\nconst dot", 1)[0]
    assert "pedida=tab" in corpo and "if(tab!==pedida)return render(true)" in corpo


def test_iris_define_o_link_do_card_que_ela_usa():
    # linkKey morava só dentro da aba Odisseu: a aba Íris quebrava com "linkKey is not defined"
    assert "const linkKey" in (RAIZ / "gateway/static/iris_painel.js").read_text(encoding="utf-8")


CENA = (D / "omega_cena.js").read_text(encoding="utf-8")
OMEGA = (RAIZ / "gateway/static/omega_painel.js").read_text(encoding="utf-8")


def test_omega_usa_a_cena_nova_e_continua_com_o_grafo_de_metricas():
    assert "/static/olimpo/omega_cena.js" in P
    assert "renderCenaOmega(data, st" in OMEGA and "${renderFaixaOmega()}" in OMEGA and "renderSvgGrafoMetricas(gm" in OMEGA
    assert "#090d16" not in OMEGA.split("function renderSvgGrafoMetricas", 1)[1].split("window.omSetModoGrafo", 1)[0]
    assert "conselho/selfie.jpg" in CENA and "abrirEstela(" in CENA


def test_ordem_dos_guardioes_na_cena_e_o_roster():
    ordem = re.findall(r'"([\w-]+)"', CENA.split("const ORDEM = [", 1)[1].split("];", 1)[0])
    assert sorted(ordem) == sorted(panteao.PANTEAO)


def test_omega_nao_martela_o_panteao_pesado():
    # /v1/admin/panteao leva de 5 a 60 s: só em segundo plano, a cada 2 min, e nunca com a aba escondida
    assert "PESADO_MS = 120000" in CENA and "buscar(PANTEAO, PESADO_MS)" in CENA
    assert "if (document.hidden) return;" in CENA and "clearInterval(relogio)" in CENA
    assert "prefers-reduced-motion" in CSS


CONSELHO = (D / "conselho.js").read_text(encoding="utf-8")


def test_olimpo_e_so_dos_13_guardioes_e_tem_a_imagem_aprovada():
    from gateway import semideuses
    figuras = CONSELHO.split("const FIGURAS = {", 1)[1].split("};", 1)[0]
    ids = re.findall(r'"?([\w-]+)"?: \["', figuras)
    assert sorted(ids) == sorted(panteao.PANTEAO) and len(ids) == 13
    casa = CONSELHO.split("const CASA = {", 1)[1].split("}", 1)[0]      # os nomes dos seis continuam valendo no resto do painel
    assert sorted(re.findall(r'"?([\w-]+)"?: "', casa)) == sorted(semideuses.SEMIDEUSES)
    assert "conselho/selfie.jpg" in CONSELHO and (D / "conselho/selfie.jpg").is_file()      # a imagem aprovada pelo Felipe
    assert "/static/olimpo/conselho.js" in P and "renderConselho(st)" in P


def test_telas_novas_sao_palco_em_tela_cheia_e_guardam_os_registros():
    for nome in ("conselho", "tartaro_vivo", "panteao_vivo", "conversa", "semideuses_casa"):
        assert 'class="palco-cheio' in (D / f"{nome}.js").read_text(encoding="utf-8"), nome
    assert 'class="palco-cheio omega-palco"' in OMEGA
    # tabela e controle antigos ficam escondidos, nunca removidos: um botão abre
    assert "#app:not(.registros) #view:has(.palco-cheio)>*:not(.palco-cheio)" in CSS
    assert "window.abrirRegistros" in (D / "olimpo_vivo.js").read_text(encoding="utf-8")


PALCO = (D / "palco_vivo.js").read_text(encoding="utf-8")
TARTARO = (D / "tartaro_vivo.js").read_text(encoding="utf-8")


def test_viloes_do_tartaro_sao_o_elenco_que_o_sistema_ja_tem():
    from gateway import tartaro
    padrao = r'(\w+): (?:\[|\{ nome: )"([^"]+)", (?:erro: )?"([^"]+)"'
    novo = re.findall(padrao, TARTARO.split("const VILOES = {", 1)[1].split("};", 1)[0])
    antigo = re.findall(padrao, (RAIZ / "painel-anim/src/mito/tartaro/dados.ts").read_text(encoding="utf-8"))
    assert sorted(novo) == sorted(antigo)
    assert sorted(c for c, _, _ in novo) == sorted(tartaro.CATEGORIAS_ERRO)


def test_tartaro_e_leve_e_anima_so_pelo_log():
    assert "renderTartaroVivo(v.querySelector" in P and "met.metricas_bad" not in P.split("async tartaro(v){", 1)[1].split("async esteira(v){", 1)[0]
    # o laço é um só, em palco_vivo.js: para fora da tela, respeita movimento reduzido e tem teto de partículas
    assert "document.hidden || !s.visivel" in PALCO and "prefers-reduced-motion" in PALCO and "teto *" in PALCO
    assert "Palco.cena({" in TARTARO and "requestAnimationFrame" not in TARTARO
    assert "/v1/admin/panteao" not in TARTARO


@pytest.mark.skipif(shutil.which("node") is None, reason="sem node")
def test_mudancas_do_log_nasceu_repetiu_resolveu():
    prova = """
    global.window={};global.document={addEventListener(){}};require(process.argv[1]);
    const {mudancas,foto,agrupar,nivelLava}=window._tartaroTeste;
    const e=(id,fp,o={})=>({erro_id:id,fingerprint:fp,categoria_erro:'timeout',agente:'atlas',severidade:'media',ocorrencias:1,status:'aberto',criado_em:1000,...o});
    const a=foto([e('1','A'),e('2','B')]), tipos=(l)=>mudancas(a,l,1000).map(x=>x.tipo).join();
    console.log(JSON.stringify([
      mudancas(null,[e('1','A')],1000).length,                       // primeira leitura não anima
      tipos([e('1','A'),e('2','B')]),                                // nada mudou
      tipos([e('1','A',{ocorrencias:3}),e('2','B')]),                // mais ocorrências
      tipos([e('1','A'),e('9','A'),e('2','B')]),                     // mesma causa com erro_id da hora seguinte
      tipos([e('1','A'),e('2','B'),e('3','C')]),                     // causa nova
      tipos([e('1','A',{status:'resolvido'}),e('2','B')]),           // resolvido
      tipos([e('2','B')]),                                           // só saiu da lista: não é vitória
      agrupar([e('1','A',{ocorrencias:4}),e('9','A'),e('2','B',{status:'resolvido'})]).map(g=>[g.id,g.oc,g.nivel]),
      mudancas(a,[e('2','B')],1000,1000,true).map(x=>[x.tipo,x.causa]),   // leitura que trouxe o log inteiro: sumiu, foi vencido
      [nivelLava(null,50),nivelLava(1159,50)>0.95,nivelLava(12,50)<0.15],
    ]))"""
    r = subprocess.run(["node", "-e", prova, str(D / "tartaro_vivo.js")], capture_output=True, text=True, timeout=20)
    assert json.loads(r.stdout or "null") == [0, "", "repetiu", "repetiu", "nasceu", "resolveu", "", [["A", 5, 1]], [["resolveu", "A"]], [0, True, True]], r.stderr


GALERIA = (D / "panteao_vivo.js").read_text(encoding="utf-8")
CONVERSA = (D / "conversa.js").read_text(encoding="utf-8")


def test_panteao_tem_galeria_e_guarda_os_cartoes_completos():
    pan = P.split("async panteao(v){", 1)[1].split("async semideuses(v){", 1)[0]
    assert "renderGaleria(v.querySelector" in pan and "ags.filter(a=>window._panTodos||a.id===sel)" in pan
    for botao in ("/rodar'", "/diagnosticar'", "/retomar'", "/pausar'", "/v1/admin/panteao/chamar-n2"):
        assert botao in pan


def test_conversa_so_usa_canais_que_existem():
    from gateway import main
    rotas = set(re.findall(r'"(/v1/[^"]+)"|`(/v1/[^`]+)`', CONVERSA))
    usadas = {re.sub(r"\$\{[^}]*\}", "{app}", a or b) for a, b in rotas}
    assert usadas == {"/v1/admin/semideuses", "/v1/admin/semideuses/{app}", "/v1/admin/semideuses/{app}/chat", "/v1/admin/olimpo", "/v1/admin/olimpo/comando"}
    assert usadas <= set(main.app.openapi()["paths"])
    assert "ainda não tem conversa direta" in CONVERSA


def test_cor_de_nivel_no_panteao_fica_legivel_no_marmore():
    pan = P.split("async panteao(v){", 1)[1].split("async semideuses(v){", 1)[0]
    assert pan.count("color-mix(in srgb,") == 3
    assert not re.search(r'style="color:\$\{esc\((?:rnv|nv|mNv)\.cor', pan)


def test_todo_vilao_tem_corpo_que_se_mexe_e_nenhuma_imagem_parada():
    from gateway import tartaro
    elenco = (D / "tartaro_elenco.js").read_text(encoding="utf-8").split("const FICHAS = {", 1)[1].split("\n  };", 1)[0]
    assert sorted(re.findall(r"^    (\w+): \{", elenco, re.M)) == sorted(tartaro.CATEGORIAS_ERRO)
    assert "olimpo/vilao" not in TARTARO and not (D / "vilao").exists()


def test_semideuses_tem_casa_propria_no_menu_e_saem_do_panteao():
    from gateway import semideuses
    casa, menu = (D / "semideuses_casa.js").read_text(encoding="utf-8"), (D / "olimpo_vivo.js").read_text(encoding="utf-8")
    ordem = re.findall(r'"([^"]+)"', casa.split("const ORDEM = [", 1)[1].split("]", 1)[0])
    assert sorted(ordem) == sorted(semideuses.SEMIDEUSES) and all((D / "cena" / f"{a}.jpg").is_file() for a in ordem)
    areas = re.findall(r'^    \["([^"]+)", \[', menu.split("const AREAS = [", 1)[1].split("];", 1)[0], re.M)
    assert areas == ["Ômega", "Olimpo", "Semideuses", "Tártaro", "Panteão", "Fila e Esteira", "Apps e Dados"]
    assert "renderSemideuses(lista)" in P and '"Semideuses"' not in GALERIA
    assert "sem dados ainda" in casa


def test_animacao_carrega_o_motor_antes_das_cenas_e_sem_biblioteca():
    ordem = [P.index(f"/static/olimpo/{a}.js") for a in ("palco_vivo", "assinaturas", "omega_cena", "conselho", "tartaro_elenco", "tartaro_vivo", "panteao_vivo", "semideuses_casa")]
    assert ordem == sorted(ordem)
    marcas = (D / "assinaturas.js").read_text(encoding="utf-8")
    for agente in _agentes():      # cada guardião e semideus tem a marca dele
        assert re.search(rf'^    "?{re.escape(agente)}"?: \(', marcas, re.M), agente
    assert "trocarTela(k)" in P and "drawImage(vd" not in TARTARO      # copiar o vídeo por quadro custava 30 ms


@pytest.mark.skipif(shutil.which("node") is None, reason="sem node")
def test_arena_do_tartaro_andares_chefe_vagas_e_multidao():
    prova = """
    global.window={};global.document={addEventListener(){}};require(process.argv[1]);
    const {mudancas,foto,juntar,arrumar,vidas,combo,mesclar,FOGO}=window._tartaroTeste;
    const e=(id,o={})=>({erro_id:id,fingerprint:id,categoria_erro:'timeout',agente:'atlas',ocorrencias:1,status:'aberto',criado_em:1000,...o});
    const evs=juntar(mudancas(foto([e('1'),e('2',{fingerprint:'1'}),e('3')]),[e('1',{ocorrencias:5}),e('2',{fingerprint:'1',ocorrencias:3}),e('3',{ocorrencias:2})],1000));
    const g=Array.from({length:40},(_,i)=>({id:'c'+i,cat:'timeout',oc:i===3?900:i+1,nivel:1+i%3}));
    const ok=(W)=>{const {chao,lug,fora}=arrumar(g,W,900),m=[...lug.values()];return m.length+fora.length===40&&lug.get('c3').chefe&&m.every(v=>v.alt<=lug.get('c3').alt&&v.x0>=0&&v.x1<=W&&v.x0<=v.x1&&chao[v.p])&&new Set(m.map(v=>v.vaga)).size===m.length};
    const y=(id)=>{const r=arrumar(g.slice(0,9),1440,900);return r.chao[r.lug.get(id).p].y};
    const antes=arrumar(g.slice(0,9),1440,900), depois=arrumar(g.slice(0,9).filter(x=>x.id!=='c8'),1440,900,{vagas:antes.vagas});
    const quente=arrumar(g,1440,900,{quentes:new Set(['c0'])}), v=vidas([e('a',{ocorrencias:100}),e('b',{ocorrencias:9}),e('c',{status:'resolvido',ocorrencias:50})]);
    let c={n:0,t:-99}; const n=[];for(const t of [0,9,18,40]){c=combo(c,1,t);n.push(c.n)}
    console.log(JSON.stringify([
      evs.map(x=>[x.causa,x.n]),                                      // um golpe por causa, somando as horas dela
      [390,768,1024,1440,1920].every(ok),                              // o maior é o chefe; ninguém sai da tela nem divide vaga
      y('c0')>y('c1')&&y('c1')>y('c2'),                                // N1 embaixo, N3 perto da saída
      [...depois.vagas].every(([id,k])=>antes.vagas.get(id)===k),      // quem sai não desloca os outros
      [arrumar(g,1440,900).lug.has('c0'),quente.lug.has('c0')],        // quem acabou de mudar no log sai da multidão
      [v.get('a')===1,v.get('b')>0&&v.get('b')<1,v.get('c')],
      n, mesclar([e('1',{atualizado_em:9,ocorrencias:7}),e('2')],[e('1',{atualizado_em:5})],false).map(x=>[x.erro_id,x.ocorrencias]),
      FOGO.every((f,i)=>!i||f.alt>FOGO[i-1].alt)&&new Set(FOGO.map(f=>f.fora)).size===4, arrumar([],700,900).lug.size]))"""
    r = subprocess.run(["node", "-e", prova, str(D / "tartaro_vivo.js")], capture_output=True, text=True, timeout=20)
    assert json.loads(r.stdout or "null") == [[["1", 6], ["3", 1]], True, True, True, [False, True], [True, True, 0], [1, 2, 3, 1], [["1", 7], ["2", 1]], True, 0], r.stderr
