AUTOMAÇÃO DE B.Os — COMO EXECUTAR NO PC

REQUISITOS
- Windows 10/11
- Python 3.10 ou superior
- Pacote pypdf

INSTALAÇÃO
1. Instale o Python pelo site oficial do Python.
2. Abra o Prompt de Comando.
3. Entre na pasta deste projeto.
4. Execute:
   pip install pypdf

EXECUTAR
python Automacao_BOs.py

COMO USAR
1. Coloque os PDFs novos em:
   Área de Trabalho\DIGITALIZAÇÃO

2. Mantenha as pastas reais no formato:
   Área de Trabalho\26 - 36780
   Área de Trabalho\26 - 36781
   etc.

3. Essas pastas reais são somente consultadas. O programa não deve apagar nem retirar LAUDO, FTMA, FOTO, VISTORIA etc. delas.

4. Abra o programa e clique em ANALISAR.

5. Se um Documento de Origem tiver OP manuscrita que não possa ser identificada, o programa pede confirmação.

6. Revise a aba CONFERÊNCIA.

7. Clique em PROCESSAR.

OBSERVAÇÃO IMPORTANTE
Esta é uma primeira versão funcional/MVP. O reconhecimento automático depende do texto que o PDF permite extrair. Quando você tiver PDFs reais/anônimos, devemos testar e ajustar os padrões de TG, OP, REV e os nomes dos documentos antes de usar em produção.

NÃO USAR EM PRODUÇÃO COM DOCUMENTOS OFICIAIS SEM TESTE E VALIDAÇÃO.


ALTERAÇÃO DESTA VERSÃO
- Não cria pasta de OP.
- Não cria pastas intermediárias com os nomes MERCADORIA ou MERCADORIA E VEICULO.
- Cada resultado final é diretamente uma pasta no formato: 26 - <número do TG>.
- Se houver pendência, o sufixo é colocado no próprio nome da pasta, por exemplo: 26 - 36780 - AGUARDANDO FTMA.
