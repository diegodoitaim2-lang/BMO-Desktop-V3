# Instalação do BMO Desktop

Guia passo a passo para instalar o BMO no Windows.

---

## Pré-requisitos

- **Windows 10** ou superior (64 bits)
- **4 GB de RAM** (8 GB recomendado)
- **2 GB** de espaço livre em disco
- Conexão com internet para baixar o instalador

---

## Instalação via Instalador (Recomendado)

### Passo 1: Baixar

Para validar este candidato, use o instalador gerado a partir da revisão V3 com a identidade `com.bmo.desktop.v3`. A release antiga `bmo-build-23` tem outro desinstalador. Use-a somente na VM descartável do ensaio de coexistência descrito abaixo.

### Passo 2: Executar

Abra o setup V3 verificado e confirme que o nome exibido é **BMO Desktop V3**. Prossiga com a instalação no diretório próprio do candidato.

### Passo 3: Iniciar

- Um atalho **BMO Desktop V3** será criado na Área de Trabalho
- Dê dois cliques para abrir
- O BMO iniciará automaticamente o backend Python e abrirá a interface

### Passo 4: Configurar

Ao abrir pela primeira vez:

1. Vá em **Provedores** na barra lateral
2. Escolha seu provedor (OpenRouter recomendado)
3. Insira sua chave de API
4. Clique em **Salvar**
5. Vá em **Voz** para configurar microfone e voz

---

## Instalação a Partir do Código Fonte

Para desenvolvedores ou usuários avançados:

```bash
# Clone o repositório
git clone https://github.com/seu/bmo.git
cd bmo

# Instale as dependências do Node.js
npm install

# Instale as dependências Python
pip install -r requirements.txt

# Compile o frontend
npm run build

# Inicie em modo desenvolvimento
npm run electron:dev
```

---

## Primeira Inicialização

### Sem chave de API

O BMO pode funcionar sem chave de API usando:
- **Ollama** (modelos locais) — instale o Ollama e configure no painel Provedores
- Modelos gratuitos do OpenRouter (ex: `gpt-oss-120b:free`)

### Testando a instalação

1. Digite algo no chat, por exemplo: "Olá BMO!"
2. Aguarde a resposta
3. Se funcionar, a instalação está completa

---

## Solução de Problemas na Instalação

| Problema | Solução |
|---|---|
| SmartScreen bloqueia | Clique em "Mais informações" → "Executar assim mesmo" |
| Antivírus alerta | Adicione exceção para a pasta do BMO |
| Backend não inicia | Verifique se o Python está na lista de aplicativos permitidos |
| Porta 8787 ocupada | Feche outros aplicativos que usam esta porta |
| Áudio não funciona | Verifique drivers de áudio e configure microfone no Windows |

---

## Desinstalação

Em **Configurações do Windows → Aplicativos**, selecione a entrada exata **BMO Desktop V3**. A desinstalação padrão do V3 preserva o perfil Electron em `%APPDATA%\BMO Desktop V3` e os dados do backend em `%USERPROFILE%\.bmo-v3`, ou no caminho explícito de `BMO_HOME`. O V3 inicia com perfil separado. O desinstalador antigo, inclusive o do build 23, pode apagar `%LOCALAPPDATA%\BMO`.

### Preparar os insumos do candidato

Na raiz do checkout, disponibilize uma cópia local autorizada de `runtime/wakeword.onnx` (SHA-256 `2b359120c5facbc7cfe58e87812cb7c303b697f3360cb99d3cd6f9a5e1dd64b9`). É possível usar cópias locais dos outros modelos nos caminhos de `tools/download_runtime_models.py`. Para um checkout sem transferência automática do Git LFS, defina `GIT_LFS_SKIP_SMUDGE=1` antes do checkout.

```bat
python tools\download_runtime_models.py
if errorlevel 1 exit /b 1
python tools\check_windows_assets.py
if errorlevel 1 exit /b 1
```

O recuperador conserva arquivos que já correspondem ao hash e só substitui o destino depois de verificar o download. Os dois comandos precisam sair com código zero antes do build. Para o candidato privado, a chamada de empacotamento em `build_vm.bat` é `node_modules\.bin\electron-builder.cmd --win nsis --x64 --publish never`. Ela dispensa token de publicação.

### Verificação em VM Windows descartável

1. Use uma conta de teste em uma VM com snapshot e somente dados fictícios. Instale o build 23 nessa VM, encerre o app pela bandeja e crie um arquivo marcador em cada perfil antigo: `%LOCALAPPDATA%\BMO`, `%USERPROFILE%\.bmo` e `%APPDATA%\BMO`. Registre conteúdo, destinos dos atalhos, entrada de inicialização e caminho do desinstalador antigo.
2. No checkout do candidato, use `build_vm.bat` e `python tools/check_windows_build.py`. Execute o setup verificado de `electron-release` com o diretório padrão. Confira duas entradas distintas em Aplicativos e dois atalhos com destinos distintos. Abra somente o V3, altere uma preferência e confira os arquivos nos dois perfis V3. Teste ligar e desligar o início automático e compare o valor legado em `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`.
3. Encerre o V3, coloque um marcador nos dois perfis V3 e instale um segundo candidato com versão superior e o mesmo appId V3. Verifique novamente os cinco marcadores, as entradas e os atalhos. O atalho V3 deve abrir a versão atualizada.
4. Encerre o V3 e remova apenas **BMO Desktop V3** por Aplicativos. Confirme os cinco marcadores, a remoção do atalho e registro de instalação V3, e a preservação do executável, atalho, registro e início automático antigos. Restaure o snapshot para encerrar o ensaio. As versões compartilham portas locais e devem ser abertas uma por vez.
