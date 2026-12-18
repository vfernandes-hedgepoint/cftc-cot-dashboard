"""Passos em bash do workflow do robô do 公检 (.github/workflows/capture-china-inspection.yml), rodados num repositório
descartável com um remoto "bare" no lugar do GitHub.

O script vem do próprio yml (o bloco "run:" do passo), não de uma cópia: o que se testa é o que o GitHub executa.
Origem: a rodada 48294558236 (09/12/2026) ficou vermelha porque, antes da primeira captura, data/processed/china_production/ não
existe e "git add -- data/processed/china_production/" morre com código 128. A simulação de 08/12 foi feita à mão, com a pasta já
criada, e não pegou o caso; daí este teste ficar no repositório.

Precisa de bash e git: no Windows, o bash do Git for Windows (ao lado do git.exe); na nuvem, o do sistema.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
WORKFLOW = RAIZ / ".github" / "workflows" / "capture-china-inspection.yml"
PASSO_COMMIT = "Commit no main (só data/processed/china_production/, só se mudou)"
PASSO_RESUMO_FALHA = "Resumo de falha"
MENSAGEM = "dados(producao): teste do repositório descartável"


def _caminho_bash() -> str:
    # No Windows, "bash" no PATH pode ser o do WSL; o certo é o do Git for Windows, em <Git>/bin/bash.exe.
    if sys.platform == "win32":
        git = shutil.which("git")
        if git:
            for pasta in Path(git).resolve().parents:
                candidato = pasta / "bin" / "bash.exe"
                if candidato.exists():
                    return str(candidato)
    bash = shutil.which("bash")
    if not bash:
        pytest.fail("sem bash para rodar os passos do workflow (no Windows: instale o Git for Windows)")
    return bash


def bloco_run_do_passo(nome_passo: str) -> str:
    """Texto do "run: |" do passo, sem o recuo do yml (sem PyYAML, que o projeto não instala)."""
    linhas = WORKFLOW.read_text(encoding="utf-8").splitlines()
    inicio = linhas.index(f"      - name: {nome_passo}")
    i = inicio + 1
    while linhas[i].strip() != "run: |":
        assert not linhas[i].startswith("      - "), f"o passo {nome_passo!r} não tem run: |"
        i += 1
    script = []
    for linha in linhas[i + 1:]:
        if linha.strip() and not linha.startswith(" " * 10):
            break
        script.append(linha[10:])
    return "\n".join(script).rstrip() + "\n"


def _ambiente_isolado(pasta: Path) -> dict:
    # Sem GIT_* herdado (um hook poderia apontar para o repositório de verdade) e sem a configuração do Rocco
    # (gpgsign, autocrlf...): o git do teste só enxerga a pasta temporária.
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    vazio = pasta / "gitconfig_vazio"
    vazio.write_text("", encoding="utf-8")
    ambiente.update(GIT_CONFIG_GLOBAL=str(vazio), GIT_CONFIG_NOSYSTEM="1")
    return ambiente


def _git(cwd: Path, ambiente: dict, *args: str) -> str:
    feito = subprocess.run(["git", "-c", "user.name=Teste", "-c", "user.email=teste@exemplo.invalid", *args],
                           cwd=cwd, env=ambiente, capture_output=True, text=True, encoding="utf-8", check=True)
    return feito.stdout.strip()


@pytest.fixture
def repos(tmp_path):
    """Remoto bare com um commit sem data/processed/china_production/ (como o main antes da primeira captura) e o clone do robô."""
    ambiente = _ambiente_isolado(tmp_path)
    remoto, robo = tmp_path / "remoto.git", tmp_path / "robo"
    _git(tmp_path, ambiente, "init", "--bare", "-b", "main", str(remoto))
    _git(tmp_path, ambiente, "clone", str(remoto), str(robo))
    _git(robo, ambiente, "switch", "-c", "main")
    (robo / "README.md").write_text("vitrine\n", encoding="utf-8")
    _git(robo, ambiente, "add", "README.md")
    _git(robo, ambiente, "commit", "-m", "início")
    _git(robo, ambiente, "push", "origin", "main")
    return {"tmp": tmp_path, "remoto": remoto, "robo": robo, "ambiente": ambiente}


def rodar_passo(repos, nome_passo: str, **variaveis: str) -> tuple[int, str, str]:
    """Roda o bloco do passo como o GitHub (bash -e) e devolve (código, resumo, saída)."""
    script = repos["tmp"] / "passo.sh"
    script.write_bytes(bloco_run_do_passo(nome_passo).encode("utf-8"))
    resumo = repos["tmp"] / "resumo.md"
    ambiente = dict(repos["ambiente"], GITHUB_STEP_SUMMARY=resumo.as_posix(), **variaveis)
    feito = subprocess.run([_caminho_bash(), "-e", script.as_posix()], cwd=repos["robo"], env=ambiente,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    texto_resumo = resumo.read_text(encoding="utf-8") if resumo.exists() else ""
    return feito.returncode, texto_resumo, feito.stdout + feito.stderr


def rodar_commit(repos, ramo: str = "refs/heads/main") -> tuple[int, str, str]:
    return rodar_passo(repos, PASSO_COMMIT, MENSAGEM_COMMIT=MENSAGEM, RAMO=ramo)


def commits_no_remoto(repos) -> list[str]:
    return _git(repos["remoto"], repos["ambiente"], "log", "--format=%s", "main").splitlines()


def _gravar_csv(repos, conteudo: str = "data_corte;mil_toneladas_china\n2026-12-08;5012.3\n") -> None:
    pasta = repos["robo"] / "data" / "processed" / "china_production"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "inspecao_algodao_china_cottonchina.csv").write_bytes(conteudo.encode("utf-8"))


def test_pasta_inexistente_e_rodada_verde_sem_commit(repos):
    # O bug da rodada 48294558236: "sem manchete agora" antes da primeira captura, sem data/processed/china_production/.
    assert not (repos["robo"] / "data" / "processed" / "china_production").exists()
    codigo, resumo, saida = rodar_commit(repos)
    assert codigo == 0, saida
    assert "Commit: nenhum (nada mudou em data/processed/china_production/)." in resumo
    assert commits_no_remoto(repos) == ["início"]


def test_pasta_vazia_e_rodada_verde_sem_commit(repos):
    (repos["robo"] / "data" / "processed" / "china_production").mkdir(parents=True)
    codigo, resumo, saida = rodar_commit(repos)
    assert codigo == 0, saida
    assert "nada mudou em data/processed/china_production/" in resumo
    assert commits_no_remoto(repos) == ["início"]


def test_primeira_captura_vira_um_commit_no_main_so_com_dados_producao(repos):
    _gravar_csv(repos)
    codigo, resumo, saida = rodar_commit(repos)
    assert codigo == 0, saida
    assert commits_no_remoto(repos) == [MENSAGEM, "início"]
    tocados = _git(repos["remoto"], repos["ambiente"], "show", "--name-only", "--format=", "main").splitlines()
    assert tocados == ["data/processed/china_production/inspecao_algodao_china_cottonchina.csv"]
    assert f"` {MENSAGEM}" in resumo
    autor = _git(repos["remoto"], repos["ambiente"], "log", "-1", "--format=%an", "main")
    assert autor == "github-actions[bot]"


def test_dado_igual_ao_do_main_nao_commita(repos):
    _gravar_csv(repos)
    assert rodar_commit(repos)[0] == 0
    _gravar_csv(repos)  # a rodada seguinte regrava os mesmos bytes
    codigo, resumo, saida = rodar_commit(repos)
    assert codigo == 0, saida
    assert "nada mudou em data/processed/china_production/" in resumo
    assert commits_no_remoto(repos) == [MENSAGEM, "início"]


def test_mudanca_fora_de_dados_producao_e_erro_sem_commit(repos):
    _gravar_csv(repos)
    (repos["robo"] / "sobrou.txt").write_text("x\n", encoding="utf-8")
    codigo, resumo, saida = rodar_commit(repos)
    assert codigo == 1
    assert "sobrou.txt" in saida
    assert "fora de data/processed/china_production/; nada commitado" in resumo
    assert commits_no_remoto(repos) == ["início"]


def test_rodada_fora_do_main_nao_commita(repos):
    _gravar_csv(repos)
    codigo, resumo, saida = rodar_commit(repos, ramo="refs/heads/demanda-2-robo-correcao")
    assert codigo == 0, saida
    assert "rodada de teste em refs/heads/demanda-2-robo-correcao" in resumo
    assert commits_no_remoto(repos) == ["início"]


def test_main_andou_durante_a_rodada_rebase_e_push(repos):
    # O Rocco fez push enquanto o robô capturava: o primeiro push é recusado, o rebase traz o commit dele.
    rocco = repos["tmp"] / "rocco"
    _git(repos["tmp"], repos["ambiente"], "clone", str(repos["remoto"]), str(rocco))
    (rocco / "ESTADO.md").write_text("estado\n", encoding="utf-8")
    _git(rocco, repos["ambiente"], "add", "ESTADO.md")
    _git(rocco, repos["ambiente"], "commit", "-m", "commit do Rocco")
    _git(rocco, repos["ambiente"], "push", "origin", "main")
    _gravar_csv(repos)
    codigo, resumo, saida = rodar_commit(repos)
    assert codigo == 0, saida
    assert commits_no_remoto(repos) == [MENSAGEM, "commit do Rocco", "início"]


def test_resumo_de_falha_diz_qual_passo_falhou(repos):
    # O caso da rodada 48294558236: captura verde, commit vermelho.
    codigo, resumo, saida = rodar_passo(
        repos, PASSO_RESUMO_FALHA, ESTADO="sem manchete agora", PASSO_CHECKOUT="success", PASSO_PYTHON="success",
        PASSO_DEPENDENCIAS="success", PASSO_CAPTURA="success", PASSO_COMMIT="failure")
    assert codigo == 0, saida
    assert f"Passo que falhou: **{PASSO_COMMIT}**." in resumo
    assert "Estado da captura: sem manchete agora." in resumo


def test_resumo_de_falha_com_captura_vermelha_e_commit_que_nao_rodou(repos):
    codigo, resumo, saida = rodar_passo(
        repos, PASSO_RESUMO_FALHA, ESTADO="bloqueado", PASSO_CHECKOUT="success", PASSO_PYTHON="success",
        PASSO_DEPENDENCIAS="success", PASSO_CAPTURA="failure", PASSO_COMMIT="")
    assert codigo == 0, saida
    assert "Passo que falhou: **Capturar a manchete (robots.txt e home)**." in resumo


def test_resumo_de_falha_sem_passo_identificado(repos):
    codigo, resumo, saida = rodar_passo(repos, PASSO_RESUMO_FALHA, ESTADO="erro", PASSO_CHECKOUT="",
                                        PASSO_PYTHON="", PASSO_DEPENDENCIAS="", PASSO_CAPTURA="", PASSO_COMMIT="")
    assert codigo == 0, saida
    assert "Passo que falhou: **não identificado**." in resumo


def test_nomes_no_resumo_de_falha_batem_com_os_passos_do_workflow():
    # Os nomes no resumo de falha são cópia dos "name:" (o GitHub não dá o nome pelo id); renomear um passo sem
    # mexer no resumo faria o resumo apontar um passo que não existe.
    texto = WORKFLOW.read_text(encoding="utf-8")
    bloco = bloco_run_do_passo(PASSO_RESUMO_FALHA)
    for nome in ("Baixar o código", "Instalar Python 3.11", "Instalar dependências",
                 "Capturar a manchete (robots.txt e home)", PASSO_COMMIT):
        assert f"- name: {nome}" in texto
        assert nome in bloco
