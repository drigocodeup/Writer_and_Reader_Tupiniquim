
# Comandos para rodar o aplicativo RFID Desk Reader Manager
cd C:\Users\CESS UFF\Projetos_CESS\Write_reader_Tupiniquim\Writer_and_Reader_Tupiniquim
..\.venv\Scripts\python.exe main.py

# RFID Desk Reader Manager

Aplicacao desktop em Python/PySide6 para leitura, gravacao, configuracao e exportacao de dados de um leitor RFID USB de mesa M-ID10S.

Nesta versao, a interface esta focada no equipamento USB. Quando o leitor opera como HID/Keyboard, ele envia o EPC para o campo "Entrada USB" na aba Leitura. Se o equipamento aparecer como USB serial no Windows, o botao "Scan USB" lista a porta detectada para futura integracao do protocolo nativo.

## Requisitos

- Python 3.11+
- PySide6
- pyserial
- requests

## Como executar

```bash
pip install -r requirements.txt
python main.py
```

## Funcionalidades

- Tela inicial com identidade TupiniquimLabel.
- Conexao USB apenas, com varredura de dispositivos USB serial quando disponivel.
- Leitura por entrada USB HID/Keyboard no campo "Entrada USB".
- Captura automatica de EPC digitado pelo leitor na janela, aceitando `STX`, `ETX` e `Enter`.
- Leitura continua com `QTimer` mantendo a captura USB ativa.
- Atualizacao de contagem quando o mesmo EPC e lido novamente.
- Exportacao CSV da tabela acumulada.
- Exportacao HTTP/Webhook com POST JSON sem travar a interface.
- Validacao de EPC e campos hexadecimais.
- Escrita, leitura, protecao e comando Kill preparados na interface para integracao com o protocolo real do leitor.
- Log centralizado com tabela e exportacao.

## Estrutura

```text
main.py
requirements.txt
README.md
app/
  __init__.py
  main_window.py
  styles.py
  models.py
  simulator.py
  validators.py
  exporters.py
  logger.py
  widgets/
    __init__.py
    connection_panel.py
    read_tab.py
    write_tab.py
    config_tab.py
    log_tab.py
icons/
references/
```

## Observacao sobre o software original

O snapshot do CFUHFReaderV3.2 indica `Protocol1=1,0x02 Head HexID 0x03 0x0D 0x0A end`, por isso a captura aceita EPC em hexadecimal finalizado por `ETX` ou `Enter`.

As DLLs do fabricante (`CFHidApi.dll`, `CFComApi.dll`, `CFNetApi.dll`) sao 32-bit. Para chamar essas DLLs diretamente com `ctypes`, e necessario rodar Python 32-bit e conhecer as assinaturas completas do SDK. No Python 64-bit atual, o caminho operacional e USB HID/Keyboard.
