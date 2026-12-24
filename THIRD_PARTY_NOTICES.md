# Avisos de terceiros

## Bibliotecas incluídas

- **Leaflet 1.9.4**, BSD-2-Clause, © 2010-2023 Vladimir Agafonkin, © 2010-2011 CloudMade. Licença em `pywel_codex/web/vendor/leaflet/LICENSE`.
- **qrcode-generator 1.4.4**, MIT, © 2009 Kazuhiko Arase. Licença em `pywel_codex/web/vendor/qrcode/LICENSE`.

- **xbox-cloud-save-downloader**, MIT, © 2026 Arda Günaydın: o login e a leitura da nuvem do Xbox em `pywel_codex/xbox.py` se baseiam nele (https://github.com/ardax12/xbox-cloud-save-downloader). Licença no início desse arquivo.

## Programa separado para o PS5 (GPL-3.0)

A pasta `ps5helper/` é um programa à parte (`PywelPS5.exe`), sob a **GNU GPL v3**, e não sob a licença MIT do resto do projeto. O Pywel Codex só o inicia e troca mensagens com ele. A licença, o aviso e o código-fonte acompanham o programa.

- **GarlicTransfer 0.4.30**, GPL-3.0, de earthonion (https://github.com/earthonion/GarlicTransfer): módulos em `ps5helper/poc`, sem alterações.
- **Save Garage**, GPL-3.0 com termos adicionais, © 2026 NotHGM: `ps5helper/poc/dt_pair.py`, sem alterações. Aviso em `ps5helper/NOTICE-save-garage.txt`. Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
- **psutil** (BSD-3-Clause) e **cryptography** (Apache-2.0 / BSD), usados por ele.

## Dependências em tempo de execução (instaladas via pip)

- cryptography (Apache-2.0 / BSD)
- numpy (BSD-3-Clause)
- Pillow (MIT-CMU)
- pywebview (BSD-3-Clause)
- PyInstaller (GPL-2.0 com exceção para empacotamento; usado só para gerar os executáveis)

## Pesquisa e documentação da comunidade

O entendimento dos formatos de arquivo de Crimson Desert (pacotes PAZ/PAMT, criptografia, saves e tabelas) se apoia em documentação pública da comunidade de modding. O código deste projeto foi escrito do zero, sem copiar código desses projetos:

- crimson-rs (MIT), Tommy Tran: documentação do formato de saves e do sistema de coordenadas do mapa.
- CrimsonAtomtic (MIT): referência do formato de pacotes.
- Editores de save da comunidade (MPL-2.0): referência da estrutura refletida dos saves.

A ideia e o fluxo de uso se inspiram no Hyrule Tracker (MIT), de jv-prado.

## Conteúdo do jogo

Nenhum arquivo, texto ou imagem de Crimson Desert é distribuído com este projeto. Tudo é lido da instalação do próprio usuário, em tempo de execução. As artes da biblioteca exibidas no Início vêm do cache local da Steam do usuário, e os ícones de conquistas vêm do CDN público da Steam. As capturas de tela em `docs/screenshots` mostram o app em uso, apenas como demonstração. Crimson Desert © Pearl Abyss Corp.
