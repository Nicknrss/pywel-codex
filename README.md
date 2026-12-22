<div align="center">

<img src="pywel_codex/web/icon.png" width="96" alt="Pywel Codex">

# Pywel Codex

**O guia 100% de Crimson Desert que lê o seu save.**
Mapa ao vivo que segue o seu personagem, a missão que você está fazendo com o passo a passo completo, facções, desafios, diário e as 41 conquistas da Steam. Tudo marcado sozinho, só com o que falta.

[![Baixar para Windows](https://img.shields.io/badge/Windows-Baixar%20setup.exe-c8402f?style=for-the-badge&logo=windows)](../../releases/latest)
[![Linux / Steam Deck](https://img.shields.io/badge/Linux-tar.gz-d4a64a?style=for-the-badge&logo=linux&logoColor=white)](../../releases/latest)

<img src="docs/screenshots/demo.gif" width="860" alt="Demonstração do Pywel Codex">

</div>

> Projeto de fã, inspirado no [Hyrule Tracker](https://github.com/jv-prado/hyrule-tracker). Sem afiliação com a Pearl Abyss.

## Destaques

| | |
|---|---|
| **Lê o save sozinho** | Acha o save mais recente e relê a cada salvamento do jogo. Nada de marcar item por item. |
| **Missão acompanhada** | A missão que você segue no jogo aparece no topo. Quando você troca de missão, o guia dela abre sozinho, com a etapa atual destacada e um mapa de onde ir. |
| **Mapa do jogo** | Desenhado no seu PC com os mesmos ingredientes do mapa do jogo: pergaminho, curvas de nível, costa em tinta, mar com ondas, névoa sobre o que fica fora dos limites e as **fronteiras oficiais** de reinos, estados e territórios. As ilhas da expansão aparecem inteiras. Mais de 30 categorias com ícones próprios, filtros *Tudo / Faltam / Feitos*, e o seu personagem sempre por cima dos ícones. |
| **Abismo** | A camada das áreas superiores, na grade hexagonal do jogo, com as Ilhas do Abismo. O mapa troca sozinho quando você sobe ao Abismo e quando volta. |
| **Sugestões pela missão** | Se a missão acompanhada é de procurados, tesouros, ruínas, labirintos…, o mapa e o overlay mostram primeiro os mais próximos dessa categoria, com seta de direção e distância. |
| **Guia 100%** | Roteiro, história, facções (ex.: *Jubas Cinzentas → Reunindo-se com companheiros 7/8*), desafios, exploração e diário. Em cada um, o que falta e onde fica. |
| **Conquistas** | As 41 da Steam, separadas em *Em progresso*, *Faltam fazer* e *Concluídas*, com o ícone, o que fazer, o progresso medido pelo save e avisos de perdíveis. |
| **Início** | Progresso 100%, últimas conquistas com data e hora, tempo de jogo total e última sessão, além do último save. |
| **10 temas** | Grafite, Ouro de Pywel, Floresta de Hernand, Deserto Escarlate e Grande Oceano, cada um em escuro e claro (ou acompanhando o sistema). |
| **Celular e overlay** | Abra no celular pela rede local com um QR code. O overlay compacto fica por cima do jogo, segue o personagem, nunca deixa o mapa encolher demais e você escolhe o que ele exibe. |
| **Atualiza sozinho** | A cada abertura o app procura uma versão nova no GitHub e instala sozinho. |

## Telas

<table>
<tr>
<td width="50%"><img src="docs/screenshots/inicio.png" alt="Início"><br><sub><b>Início</b>: sua jornada, a missão acompanhada, o progresso por área e o que está perto.</sub></td>
<td width="50%"><img src="docs/screenshots/mapa.png" alt="Mapa"><br><sub><b>Mapa do jogo</b>: pergaminho com relevo, fronteiras oficiais, o que falta e o seu personagem ao vivo.</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/mapa-abismo.png" alt="Abismo"><br><sub><b>Abismo</b>: as áreas superiores, com as Ilhas do Abismo.</sub></td>
<td><img src="docs/screenshots/overlay.png" alt="Overlay" width="300"><br><sub><b>Overlay</b>: a missão acompanhada e, por ela ser de procurados, os procurados mais perto.</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/missao-acompanhada.png" alt="Missão"><br><sub><b>Missão acompanhada</b>: passo a passo, com as etapas feitas marcadas pelo save.</sub></td>
<td><img src="docs/screenshots/guia-faccao.png" alt="Facção"><br><sub><b>Facções</b>: cada missão com a próxima etapa já aberta.</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/conquistas.png" alt="Conquistas"><br><sub><b>Conquistas</b>: o que fazer em cada uma e quanto falta.</sub></td>
<td><img src="docs/screenshots/roteiro-100.png" alt="Roteiro"><br><sub><b>Roteiro 100%</b>: uma ordem eficiente, sem perder nada.</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/inicio-claro.png" alt="Tema claro"><br><sub>Tema <b>Ouro de Pywel</b>, versão clara.</sub></td>
<td><img src="docs/screenshots/exploracao-claro.png" alt="Exploração"><br><sub><b>Exploração</b>: o que está mais perto de você, por categoria.</sub></td>
</tr>
</table>

## Instalação

### Windows
1. Baixe o **`PywelCodex-Setup-<versão>.exe`** em [Releases](../../releases/latest) e execute.
2. Ele instala só para o seu usuário (sem pedir administrador) e cria os atalhos no Menu Iniciar e, se quiser, na área de trabalho.
3. Na primeira abertura o app lê os arquivos do jogo e desenha o mapa, o que leva cerca de 1 a 2 minutos. Isso só se repete quando o jogo atualiza.

Para desinstalar, use *Configurações → Aplicativos* do Windows. Seus saves nunca são tocados.

### Linux / Steam Deck
```sh
tar xzf PywelCodex-<versão>-linux-x86_64.tar.gz
cd PywelCodex && ./install.sh      # cria o atalho "Pywel Codex" no menu
```
O app acha o jogo nas bibliotecas da Steam (inclusive Flatpak) e o save dentro do prefixo do Proton (`steamapps/compatdata/3321460`). No Linux ele abre no navegador padrão; para fechar, use **Ajustes → Fechar o Pywel Codex**. Para remover: `./install.sh --remove`.

### Pelo código-fonte
```sh
git clone https://github.com/Nicknrss/pywel-codex && cd pywel-codex
python -m venv .venv && .venv/bin/pip install -e .      # Windows: .venv\Scripts\pip
.venv/bin/python -m pywel_codex                         # --browser abre no navegador
```
Requer Python 3.11 ou mais novo. No Windows também dá para abrir pelo `Pywel Codex.bat`. Para gerar o instalador do Windows, use `.\build.ps1`.

## Atualizações automáticas

A cada abertura o app consulta a última *release* do GitHub. Se houver versão nova, ela é baixada e instalada sozinha. No Windows o instalador roda em silêncio e reabre o app; no Linux os arquivos são substituídos no lugar. Isso pode ser desligado em **Ajustes → Atualizações**.

> As atualizações usam a API pública do GitHub, então o repositório precisa ser público. Com o repositório privado, defina a variável de ambiente `PYWEL_GITHUB_TOKEN` com um token de leitura.

## No celular

Em **Ajustes → Abrir no celular**, ligue *Acesso pela rede local* e leia o QR code com o celular conectado ao mesmo Wi‑Fi. O celular só lê os dados e tem tema e camadas próprios; nada pode ser alterado por ele.

## Privacidade e segurança

- **Só leitura.** O Pywel Codex nunca altera o jogo nem os saves.
- **Nada do jogo é distribuído.** Textos, missões e o mapa são extraídos da sua instalação, na sua máquina, e ficam em cache em `%LOCALAPPDATA%\PywelCodex` (Windows) ou `~/.local/share/pywel-codex` (Linux).
- O servidor interno só atende o próprio computador, e só aceita mudanças vindas das páginas do próprio app. O acesso pela rede é opcional, somente leitura, e pode ser desligado a qualquer momento.
- O tempo de jogo e as artes da biblioteca vêm dos arquivos locais da Steam. Os ícones das conquistas vêm do CDN público da Steam.

## Perguntas

**O mapa mostra armaduras e eventos aleatórios?** Ainda não. Esses dados não existem nos arquivos do jogo como pontos fixos. Se você conhece uma fonte confiável com essas localizações, abra uma *issue*.

**Algo não foi marcado como feito.** Algumas categorias (baús, Ruínas do Abismo, Artefatos Selados) o jogo não registra no save. Para elas o app mostra a lista de locais, sem marcar como feitos.

**Funciona para quem joga no PlayStation ou no Xbox?** Ainda não. O mapa, as missões e o progresso vêm dos arquivos e do save da versão de PC, e os consoles não deixam um app de fora ler o save.

**Mudei de idioma no jogo.** Troque em **Ajustes → Idioma**. O app relê os textos no idioma novo (são 15 idiomas).

## Como funciona

| Parte | Arquivo |
|---|---|
| Leitura dos pacotes `.pamt/.paz` (ChaCha20 + LZ4) | `pywel_codex/gamefs/` |
| Tabelas estáticas e textos `.paloc` | `pywel_codex/gamefs/tables.py` |
| Catálogo (missões, objetivos, facções, diário, locais) | `pywel_codex/data/extract.py` |
| Save: descriptografia, LZ4 e o formato refletido | `pywel_codex/save/reader.py` |
| Progresso do jogador | `pywel_codex/save/progress.py` |
| Regras de 100% e conquistas | `pywel_codex/compute.py` |
| Conquistas e estado da Steam | `pywel_codex/steam.py` |
| Mapa (camadas SDF, curvas de nível, padrões e bitmap de regiões do jogo → blocos) | `pywel_codex/mapgen.py` |
| Servidor local + eventos ao vivo | `pywel_codex/server.py` |
| Atualizações (GitHub Releases) | `pywel_codex/updater.py` |
| Instalador do Windows | `installer/`, `pywel_codex/winsetup.py` |
| Interface | `pywel_codex/web/` |
| Guias escritos (conquistas, roteiro, facções) | `pywel_codex/guides/` |

## Testes
```sh
python -m pytest
```
O GitHub Actions roda os testes no Windows e no Linux, e gera o pacote Linux a cada release.

## Créditos e licença

MIT. Veja [LICENSE](LICENSE) e [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Usa Leaflet, qrcode-generator, pywebview, NumPy, Pillow e cryptography. Crimson Desert é marca da Pearl Abyss Corp.
