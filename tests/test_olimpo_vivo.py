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
REGUA = (D / "assinaturas.js").read_text(encoding="utf-8")
TOKENS = (D / "tokens.css").read_text(encoding="utf-8")
CENAS = (D / "olimpo_vivo.css").read_text(encoding="utf-8")
CSS = TOKENS + CENAS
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
        assert (RAIZ / "gateway/static" / caminho.split("?")[0]).is_file()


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
    assert "renderCenaOmega(data || window.omegaSemGrafo(" in OMEGA and "${renderFaixaOmega()}" in OMEGA and "renderSvgGrafoMetricas(gm" in OMEGA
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
    assert sorted(ids) == sorted(panteao.PANTEAO) and len(ids) == 15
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
    assert json.loads(r.stdout or "null") == [0, "", "repetiu", "repetiu", "nasceu", "resolveu", "", [["timeout", 5, 1]], [["resolveu", "A"]], [0, True, True]], r.stderr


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
    assert areas == ["Ômega", "Olimpo", "Guardiões", "Semideuses", "Tártaro", "Fila & Esteira", "Sistema"]
    assert "renderSemideuses(lista)" in P and '"Semideuses"' not in GALERIA
    assert "sem dados ainda" in casa


def test_menu_separa_todos_os_agentes_por_categoria_sem_misturar_operacao():
    menu = (D / "olimpo_vivo.js").read_text(encoding="utf-8")
    bloco = menu.split("const AREAS = [", 1)[1].split("\n  ];", 1)[0]
    por_area = {nome: re.findall(r'"([\w-]+)"', itens) for nome, itens in re.findall(r'\["([^"]+)", \[([^\]]*)\]\]', bloco)}
    # Olimpo abre em olimpo (não em horai) e reúne comando & autônomos
    assert por_area["Olimpo"] == ["olimpo", "zeus", "horai", "iris", "cura", "hercules"]
    # Guardiões reúne o Panteão e TODOS os 15 Guardiões juntos, sem espalhar pelas áreas operacionais
    assert por_area["Guardiões"][0] == "panteao"
    assert set(por_area["Guardiões"][1:]) == set(panteao.ORDEM_PANTEAO)
    blocos_g = menu.split("const GUARDIOES_BLOCOS = [", 1)[1].split("\n  ];", 1)[0]
    nos_blocos = [k for itens in re.findall(r', \[([^\]]*)\]\]', blocos_g) for k in re.findall(r'"([\w-]+)"', itens)]
    assert sorted(nos_blocos) == sorted(panteao.ORDEM_PANTEAO)
    # Semideuses expõe TODOS os 6 semideuses no menu
    semi_bloco = menu.split("const SEMIDEUSES_MENU = [", 1)[1].split("\n  ];", 1)[0]
    semi_apps = re.findall(r'\["([\w-]+)", "', semi_bloco)
    assert sorted(semi_apps) == sorted(semideuses.ORDEM_SEMIDEUSES)
    # Telas operacionais não misturam nenhum guardião nem agente autônomo
    agentes_tabs = set(panteao.ORDEM_PANTEAO) | {"olimpo", "zeus", "horai", "iris", "cura", "hercules", "talos"}
    for area_op in ("Ômega", "Tártaro", "Fila & Esteira", "Sistema"):
        assert not (set(por_area[area_op]) & agentes_tabs), f"agente misturado em {area_op}"
    # Painel completo de agentes existe e fecha/alterna limpo
    for token in ("toggleMenuAgentes", "fecharMenuAgentes", "irSemideus", "painel-agentes", "APOIO_AGENTES"):
        assert token in menu


@pytest.mark.skipif(shutil.which("node") is None, reason="sem node")
def test_menu_renderiza_todos_os_agentes_e_painel_em_node():
    tabs_raw = P.split("const TABS=[", 1)[1].split("];", 1)[0]
    prova = f"""
    const feitos = [];
    const fakeEl = () => ({{ innerHTML: '', hidden: true, setAttribute(){{}}, append(x){{ feitos.push(x); }}, querySelectorAll(){{ return []; }} }});
    const app = fakeEl();
    global.window = {{}};
    global.esc = (s) => String(s ?? '');
    global.tab = 'omega';
    global.document = {{
      addEventListener(){{}},
      getElementById(id){{ return id === 'app' ? app : id === 'painel-agentes' ? feitos[0] : null; }},
      createElement(){{ return fakeEl(); }},
      querySelector(){{ return null; }},
      querySelectorAll(){{ return []; }},
    }};
    require(process.argv[1]);
    const TABS = [{tabs_raw}];
    const navHtml = window.menuOlimpo(TABS);
    const painelHtml = feitos[0].innerHTML;
    console.log(JSON.stringify({{
      semMais: !navHtml.includes('>Mais<'),
      temBotaoAgentes: navHtml.includes('class="menu-agentes"'),
      temTodosSemi: ['Orfeu','Perseu','Pégaso','Dédalo','Quíron','Talos'].every(n => navHtml.includes(n) && painelHtml.includes(n)),
      temTodosGuardioes: ['Cérbero','Prometeu','Atlas','Odisseu','Argos','Égide','Héstia','Deméter','Hermes','Mnemosine','Arquimedes','Sócrates','Nêmesis','Jano','Caronte'].every(n => navHtml.includes(n) && painelHtml.includes(n)),
      temApoio: ['Ariadne','Iolau','Conselho N2','Oráculo N3'].every(n => painelHtml.includes(n)),
    }}));
    """
    r = subprocess.run(["node", "-e", prova, str(D / "olimpo_vivo.js")], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {
        "semMais": True,
        "temBotaoAgentes": True,
        "temTodosSemi": True,
        "temTodosGuardioes": True,
        "temApoio": True,
    }


def test_animacao_carrega_o_motor_antes_das_cenas_e_sem_biblioteca():
    ordem = [P.index(f"/static/olimpo/{a}.js") for a in ("palco_vivo", "assinaturas", "omega_cena", "conselho", "tartaro_elenco", "tartaro_vivo", "panteao_vivo", "semideuses_casa")]
    assert ordem == sorted(ordem)
    marcas = (D / "assinaturas.js").read_text(encoding="utf-8")
    for agente in _agentes():      # cada guardião e semideus tem a marca dele
        assert re.search(rf'^    "?{re.escape(agente)}"?: \(', marcas, re.M), agente
    assert "trocarTela(k)" in P and "drawImage(vd" not in TARTARO      # copiar o vídeo por quadro custava 30 ms


@pytest.mark.skipif(shutil.which("node") is None, reason="sem node")
def test_tartaro_nichos_liberdade_origem_e_luta_de_hercules():
    prova = """
    global.window={};global.document={addEventListener(){}};global.window.NOMES_AGENTES={};require(process.argv[1]);
    const {mudancas,foto,juntar,agrupar,trofeus,vidas,combo,mesclar,medidas,corpo,corrente,pct,novidades,dano,escolher,ultimaLuta,cadeia}=window._tartaroTeste;
    const e=(id,o={})=>({erro_id:id,fingerprint:id,categoria_erro:'timeout',agente:'atlas',ocorrencias:1,status:'aberto',criado_em:1000,...o});
    const evs=juntar(mudancas(foto([e('1'),e('2',{fingerprint:'1'}),e('3')]),[e('1',{ocorrencias:5}),e('2',{fingerprint:'1',ocorrencias:3}),e('3',{ocorrencias:2})],1000));
    const g=agrupar([e('1',{ocorrencias:80,agente:'prometeu',app:'sdlc'}),e('2',{ocorrencias:20,agente:'cerbero'}),e('3',{categoria_erro:'ssd_disco',ocorrencias:5,agente:'semideus',app:'admin'})]);
    const cabe=([W,H])=>{const m=medidas(W,H,120),n=[...m.nichos.values()];return n.length===15&&n.every((a,i)=>a.x>=0&&a.x+a.l<=W&&a.y+a.a<m.chao&&n.every((b,j)=>i>=j||a.x+a.l<=b.x||b.x+b.l<=a.x||a.y+a.a<=b.y||b.y+b.a<=a.y))&&n.slice(9).every(a=>a.x+a.l<=W/2-m.vao/2-m.heroi*.2||a.x>=W/2+m.vao/2)};
    const m=medidas(1440,900,120), n=[...m.nichos.values()][0], c=[0,.25,.5,1].map(corrente), cel=medidas(390,0,200,['timeout','ram_oom']);
    const v=vidas([e('a',{ocorrencias:1000}),e('b',{categoria_erro:'ram_oom',ocorrencias:5}),e('c',{categoria_erro:'ssd_disco',status:'resolvido'})]);
    let k={n:0,t:-99}; const seq=[];for(const t of [0,9,18,40]){k=combo(k,1,t);seq.push(k.n)}
    const t=(id,status,o={})=>({trabalho_id:id,categoria:'timeout',status,...o}), her={andamento:null,trabalhos:[t('1','trabalhando'),t('2','reprovado'),t('3','vencido',{categoria:'ssd_disco'})]};
    console.log(JSON.stringify([
      evs.map(x=>[x.cat,x.n]),
      [g.length,g[0].cat,g[0].oc,pct(g[0]).map(x=>[x.d,x.p]),pct(g[1])[0].d],                       // um vilão por categoria, com a origem em %
      [[1440,900],[1024,820],[1280,820],[1920,1080]].every(cabe),
      [n.l/1440,n.a/900,m.solto/900,m.heroi/900,m.vao/1440,m.lava/900].map(x=>+x.toFixed(3)), Math.abs(m.pedra-108)<3,
      [corpo(0,500,n)*22/n.a,corpo(500,500,n)*22/n.a,corpo(21,500,n)*22/n.a].map(x=>+x.toFixed(2)),
      c.every((x,i)=>!i||(x.grossa<c[i-1].grossa&&x.voltas<=c[i-1].voltas)),        // mais solto, menos corrente
      [cel.nichos.size,cel.altura>cel.lava], [v.get('timeout')===1,v.get('ram_oom')>0&&v.get('ram_oom')<.5,v.get('ssd_disco')],
      trofeus([e('1',{status:'resolvido',resolvido_em:50}),e('2',{categoria_erro:'ram_oom',status:'resolvido',resolvido_em:70})],new Set(['timeout']),[]).map(x=>[x.cat,x.quando]).filter((x,i,l)=>x[1]||i===l.length-1&&l.length===14).map(x=>x[1]?x:14),
      seq, mesclar([e('1',{atualizado_em:9,ocorrencias:7}),e('2')],[e('1',{atualizado_em:5})],false).map(x=>[x.erro_id,x.ocorrencias]),
      [novidades(null,her.trabalhos).length,novidades(new Map([['2','trabalhando'],['3','vencido']]),her.trabalhos).map(x=>x.trabalho_id)],
      [dano({ocorr_antes:9,ocorr_depois:4}),dano({ocorr_antes:9,ocorr_depois:9}),dano({ocorr_antes:9,ocorr_depois:null})],
      [escolher({...her,andamento:{etapa:'trabalhando',desde:100,familia:{categoria:'ram_oom'}}},200).vivo, escolher(her), escolher(null), ultimaLuta(her).revendo, ultimaLuta({trabalhos:[]})],
      cadeia(e('1',{agente:'cerbero',app:'falador',acao_origem:'gerar_roteiro'})).map(x=>x[1]), cadeia(e('1',{agente:'atlas'}))[0][1],
      cadeia(e('1',{agente:'mnemosine',app:'falador',solicitante:'orfeu',explicacao:'x'})).map(x=>x[1]).filter((x,i)=>i===0||i===4)]))"""
    r = subprocess.run(["node", "-e", prova, str(D / "tartaro_vivo.js")], capture_output=True, text=True, timeout=20)
    assert json.loads(r.stdout or "null") == [
        [["timeout", 7]], [2, "timeout", 100, [["prometeu", 80], ["cerbero", 20]], "desconhecido"], True, [0.09, 0.22, 0.34, 0.3, 0.1, 0.86], True, [8, 22, 14.96], True, [2, True], [True, True, 0],
        [["ram_oom", 70], 14], [1, 2, 3, 1], [["1", 7], ["2", 1]], [0, ["2"]], [5, 0, 0], [1, None, None, 1, None],
        ["falador", "gerar roteiro", "cerbero", "tempo esgotado, severidade média", "⛵ na margem, sem explicação"], "não registrado no log",
        ["orfeu, app falador", "pagas"]], r.stderr


def test_tartaro_le_o_log_a_cada_segundo_sem_cache():
    assert 'cache: "no-store"' in TARTARO and "}, 1000);" in TARTARO and "C.extraT < 15000" in TARTARO and "document.hidden) return" in TARTARO
    assert "latenciaTartaro" in TARTARO and '"Replay" : "Ao vivo"' in TARTARO


def test_estados_de_hercules_no_front_sao_os_do_backend():
    fonte = (RAIZ / "gateway/hercules.py").read_text(encoding="utf-8")
    for estado in re.findall(r"(\w+): \"", TARTARO.split("const FALHOU = {", 1)[1].split("const vetor", 1)[0].replace("const VENCEU = {", "").replace("const ETAPA = {", "")):
        assert f'"{estado}"' in fonte or f"'{estado}'" in fonte, estado
    assert '"/v1/admin/hercules"' in TARTARO


# ---- Fase 10: selo AO VIVO, estado que move o personagem, N1 e N2, Apps e Fila

def test_selo_ao_vivo_usa_a_hora_da_resposta_e_a_troca_nao_mostra_a_tela_anterior():
    vida = (D / "vida.js").read_text(encoding="utf-8")
    assert "x.t > t" in vida and "Sem resposta" in vida
    assert "saindo" not in (D / "olimpo_vivo.js").read_text(encoding="utf-8") and "v.innerHTML = window.esqueleto()" in (D / "olimpo_vivo.js").read_text(encoding="utf-8")


def test_cada_estado_move_o_personagem():
    for estado, gesto in {"ocioso": "v-respira", "vigiando": "v-olha", "trabalhando": "v-gesto", "alerta": "v-treme"}.items():
        assert re.search(rf"\[data-estado={estado}\] \.figura[^{{]*\{{animation:{gesto}", CSS), estado


def test_omega_nao_repete_agente_e_rotula_os_aneis():
    CENA_OMEGA = (D / "omega_cena.js").read_text(encoding="utf-8")
    assert '!["iris", "talos"].includes(n.id)' in CENA_OMEGA
    assert "N1 interno" in CENA_OMEGA and "N2 externo" in CENA_OMEGA and "omSetaN2" in CENA_OMEGA


def test_sem_emoji_e_sem_selfie_na_conversa():
    js = (D / "conversa.js").read_text(encoding="utf-8")
    assert "👑" not in js and "selfie.jpg" not in js and "window.semEmoji(t)" in js


def test_farol_segue_o_overview_e_a_fila_tem_um_prometeu():
    m = RAIZ / "painel-anim" / "src"
    assert "estado(a) === false" in (m / "mito/oficios/oficiosB.tsx").read_text(encoding="utf-8")
    assert 'k.agente === "prometeu"' in (m / "fila" / "FilaAoVivo.tsx").read_text(encoding="utf-8")


# ---- sistema de design único (fase 11)
def test_menu_e_componentes_tem_uma_definicao_so():
    assert CENAS.startswith('@import url("/static/olimpo/tokens.css?v=')
    for so_nos_tokens in ("#nav", "#app>header", "#clock", ".menu-topo", "--bronze:", "--ouro:", "--raio:"):
        assert so_nos_tokens in TOKENS and so_nos_tokens not in CENAS, so_nos_tokens
    for valor in ("--menu:56px", "--submenu:40px", "--bronze:#b08d57", "--ouro:#ffd98a", "--raio:18px", "--e8:8px;--e16:16px;--e24:24px;--e40:40px", "blur(12px)", "font:600 13px/var(--menu) var(--lapide);letter-spacing:2px", "--tam:48px", "animation:tela .3s"):
        assert valor in TOKENS, valor


def test_tema_escuro_so_troca_valores():
    escuro = re.search(r":root\[data-tema=escuro\]\{(.*?)\}", TOKENS, re.S).group(1)
    claro = re.search(r":root\{(.*?)\n :?.*?--menu", TOKENS, re.S).group(0)
    assert TOKENS.count("data-tema=escuro]{") == 1 and "data-tema" not in CENAS
    nomes = re.findall(r"(?:^|;)\s*([\w-]+):", escuro)
    assert nomes and all(n.startswith("--") and f"{n}:" in claro for n in nomes)
    assert not {"--menu", "--submenu", "--rodape", "--raio", "--t32"} & set(nomes)


def test_letra_so_na_escala():
    escala = {32, 24, 18, 14, 12, 10}
    soltos = {float(x) for x in re.findall(r"font-size:([\d.]+)px", CSS)} | {float(x) for x in re.findall(r"font:[^;}]*?([\d.]+)px/", CSS)}
    assert soltos <= escala | {13}      # 13 px é o item do menu, pedido à parte


def test_toda_cena_usa_o_mesmo_rodape():
    cenas = (D / "cenas.js").read_text(encoding="utf-8")
    assert cenas.count(">Registros</button>") == 1 and 'window.vestirCenas()' in JS
    telas = {"omega": RAIZ / "gateway/static/omega_painel.js", "olimpo": D / "conselho.js", "semideuses": D / "semideuses_casa.js", "tartaro": D / "tartaro_vivo.js", "panteao": D / "panteao_vivo.js", "conversar": D / "conversa.js", "ai": D / "cenas.js", "apps": D / "cenas.js"}
    for aba, arquivo in telas.items():
        texto = arquivo.read_text(encoding="utf-8")
        assert f'window.hud("{aba}"' in texto and "botaoRegistros" not in texto, aba


# ---- Fase 12: o estado é ação no Ômega; no Tártaro, sem trabalho ninguém luta
def test_tartaro_nunca_passa_replay_sozinho():
    assert TARTARO.count("revendo: 1") == 1 and TARTARO.count("ultimaLuta(C.her)") == 1      # só o clique no botão pede replay
    assert 'closest(".tar-rever")' in TARTARO and "Rever última luta" in TARTARO and "nenhum trabalho agora" in TARTARO
    assert TARTARO.count("comecar(") == 4      # a definição, o trabalho de agora (ao ler e de guarda) e o botão
    assert "if (!C.luta || !C.luta.vivo) return;" in TARTARO.split("function multidao", 1)[1][:200]


def test_omega_so_se_move_pelo_que_mudou_no_log():
    cena = (D / "omega_cena.js").read_text(encoding="utf-8")
    assert "FILA_MS = 1000" in cena and "PASSE_S = 0.8" in cena and "window.feixeDeLuz(" in cena and "(t * 120) %" in REGUA
    assert "fila.expressas" in cena      # tarefa expressa também é uso da IA
    assert '"/v1/atlas/delegacoes?limit=100"' in cena and "antes.get(d.delegacao_id) !== d.status" in cena
    assert cena.split('class="om-legenda"', 1)[1].split("</dl>", 1)[0].count("<dt") == 5
    assert '@router.get("/v1/atlas/delegacoes")' in (RAIZ / "gateway/atlas_painel.py").read_text(encoding="utf-8")


# ---- Fase 13: Íris é a mensageira na Conversar e no Ômega
def test_iris_e_personagem_na_conversa_e_so_voa_com_mensagem():
    iris = (D / "iris.js").read_text(encoding="utf-8")
    assert "/static/olimpo/iris.js" in P and P.index("olimpo/iris.js") < P.index("olimpo/omega_cena.js")
    assert "window.Iris.figura()" in CONVERSA and ".conv-iris .iris{height:36vh" in CENAS
    assert "iris-asa" in iris and "ARCO" in iris and "<image" not in iris      # desenho próprio: nenhum retrato alheio com o nome dela
    voos = [x for x in CONVERSA.splitlines() if "voar(" in x and "function voar" not in x]
    assert len(voos) == 2      # ao enviar e quando o histórico traz fala nova
    assert "a primeira leitura é histórico" in CONVERSA and "VIVO_MS" in CONVERSA


def test_iris_aparece_uma_vez_no_omega():
    cena = (D / "omega_cena.js").read_text(encoding="utf-8")
    assert cena.count("pos.iris = {") == 1 and "om-ponte" in cena and 'data-campo="iris"' not in cena


# ---- Fase 14: cabeçalho igual, Ômega que não espera e Hércules que obedece à etapa
def test_hercules_so_luta_quando_a_etapa_mexe_no_codigo():
    prova = """
    global.window={};global.document={addEventListener(){}};global.window.NOMES_AGENTES={};require(process.argv[1]);
    const {acaoDe,escolher}=window._tartaroTeste, h=3600, a=(etapa,idade)=>({etapa,desde:10*h-idade,familia:{categoria:'timeout'}});
    const l=[['trabalhando',60],['aplicando',60],['testando_antes',60],['testando',60],['reiniciando',60],['reiniciando',2*h],['trabalhando',2*h],['aplicando',2*h],['outra',5]];
    console.log(JSON.stringify([l.map(([e,i])=>acaoDe(a(e,i),10*h)),acaoDe(null),l.map(([e,i])=>+!!escolher({andamento:a(e,i)},10*h))]))"""
    r = subprocess.run(["node", "-e", prova, str(D / "tartaro_vivo.js")], capture_output=True, text=True, timeout=20)
    assert json.loads(r.stdout or "null") == [["luta", "luta", "le", "le", "le", "le", "parado", "parado", "parado"], "guarda", [1, 1, 0, 0, 0, 0, 0, 0, 0]], r.stderr
    # toda etapa que o backend grava tem regra na tela
    py = (RAIZ / "gateway/hercules.py").read_text(encoding="utf-8")
    for etapa in set(re.findall(r'_etapa\("(\w+)"', py)):
        assert etapa in TARTARO.split("const LUTA =", 1)[1][:200], etapa


def test_omega_desenha_antes_do_grafo():
    om = (RAIZ / "gateway/static/omega_painel.js").read_text(encoding="utf-8").split("window.VIEW_OMEGA = async", 1)[1]
    assert om.index("cenaOmega(v, guardado(ROTA))") < om.index("await")
    assert "omegaSemGrafo" in (D / "omega_cena.js").read_text(encoding="utf-8")


def test_faixa_do_submenu_fixa_e_arquivos_sem_cache_velho():
    faixa = TOKENS.split("#app>header::after{", 1)[1].split("}", 1)[0]
    assert "height:var(--submenu)" in faixa and "--submenu:40px" in TOKENS and ":has" not in faixa
    # o servidor não manda Cache-Control nos estáticos: mudou um arquivo daqui, suba o número nos dois lugares
    v = set(re.findall(r"/static/(?:olimpo/\w+|omega_painel)\.(?:js|css)(\?v=\d+)?\"", P)) | set(re.findall(r"/tokens\.css(\?v=\d+)?\"", CENAS))
    assert len(v) == 1 and re.fullmatch(r"\?v=\d+", v.pop())


# ---- Fase 15: a mesma régua de estado em todas as telas, uma fonte só nas Apps e nenhuma tela vazia
def test_todas_as_telas_usam_a_regua_do_omega():
    for f in ("omega_cena", "conselho"):
        t = (D / f"{f}.js").read_text(encoding="utf-8")
        assert "window.sinalDoEstado(c," in t and "window.feixeDeLuz(c," in t, f
    for f in ("semideuses_casa", "panteao_vivo", "cenas"):
        assert "window.nichoVivo(c," in (D / f"{f}.js").read_text(encoding="utf-8"), f
    nicho = REGUA.split("window.nichoVivo = ", 1)[1]
    assert "window.feixeDeLuz(" in nicho and "window.sinalDoEstado(" in nicho and "window.livraRosto(" in nicho
    rostos = REGUA.split("const NA_CENA = {", 1)[1].split("};", 1)[0]
    assert sorted(re.findall(r'"?([\w-]+)"?: \[', rostos)) == sorted(_agentes())
    assert ".pulso" not in CENAS and re.search(r"\[data-estado=alerta\]>\.semi-porta[^{]*\{animation:v-abalo", CENAS)      # cor parada saiu; erro treme


def test_apps_tem_uma_fonte_so():
    apps = (D / "cenas.js").read_text(encoding="utf-8").split("// ---- Apps:", 1)[1].split("// ---- nenhuma tela abre vazia", 1)[0]
    assert set(re.findall(r'lido\("([^"]+)"\)', apps)) == {"/v1/overview"} and "mito" not in apps
    assert "#app:has(.palco-cheio) #mito-anim{display:none" in CENAS      # o friso com a outra conta não aparece mais


def test_nenhuma_tela_abre_vazia():
    cenas = (D / "cenas.js").read_text(encoding="utf-8")
    esboco = cenas.split("const ESBOCO = {", 1)[1].split("\n  };", 1)[0]
    assert re.findall(r"^    (\w+): \(v\)", esboco, re.M) == ["olimpo", "semideuses", "panteao", "tartaro"]
    assert cenas.split("async function apps(v, original)", 1)[1].index("pintarPorto()") < cenas.split("async function apps(v, original)", 1)[1].index("await")
    conversar = (D / "conversa.js").read_text(encoding="utf-8").split("window.VIEW_CONVERSAR = async", 1)[1]
    assert conversar.index("montar(v)") < conversar.index("await")
    assert "telaFalhou(e)" in P and 'v.innerHTML=`<div class="alert">${esc(e.message)}' not in P      # leitura que falha não apaga a cena


# ---- Fase 16: todo nó do Ômega tem retrato
def test_todo_no_do_omega_tem_retrato_ou_fica_fora():
    import unicodedata
    js = (D / "olimpo_vivo.js").read_text(encoding="utf-8")
    com = set(re.findall(r'"([\w-]+)"', js.split("const OMEGA = new Set([", 1)[1].split("]);", 1)[0]))
    slug = lambda n: unicodedata.normalize("NFD", n).encode("ascii", "ignore").decode().lower()
    assert {slug(g["n2_nome"]) for g in panteao.PANTEAO.values()} <= com      # o N2 de cada guardião
    from gateway import omega
    fixos = {e["id"] for e in omega._CATALOGO_FIXO} - {"iris"} - set(_agentes())
    assert fixos <= com, fixos - com
    for a in com:
        assert (D / "rosto" / f"{a}.jpg").is_file() and (D / "cena" / f"{a}.jpg").is_file(), a
    n2 = dict(re.findall(r'(\w+): "([^"]+)"', CENA.split("const N2 = {", 1)[1].split("};", 1)[0]))
    assert n2 == {k: g["n2_nome"] for k, g in panteao.PANTEAO.items()}
    assert "window.temRetrato(n.id)" in CENA and "icone: curto" not in CENA and "base: true" not in CENA
