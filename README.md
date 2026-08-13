# Dashboard de Evolução da Manutenção

Aplicação Streamlit para explorar a aba `Dados` de um Excel enviado pelo usuário, com gráficos de evolução mensal e semanal.

## Executar

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Abra o endereço mostrado no terminal (normalmente `http://localhost:8501`) e envie o arquivo Excel. O dashboard processa o arquivo em memória e não o salva na pasta do projeto.
