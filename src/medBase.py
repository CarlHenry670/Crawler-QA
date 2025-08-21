import os
import json
import random
import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup
from time import sleep
from webdriver_manager.chrome import ChromeDriverManager

#  Arquivos de controle
PROGRESS_FILE = "progresso.json"
SPECIALTIES_FILE = os.path.join(os.path.dirname(__file__), "especialidades.txt")
CSV_FILE = "corpus_perguntas_respostas.csv"

#  Configuração do Selenium
chrome_options = Options()
chrome_options.add_argument("--start-maximized")
chrome_options.add_argument(
    "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36"
)
service = Service(ChromeDriverManager().install())
navegador = webdriver.Chrome(service=service, options=chrome_options)

#  Carregar progresso salvo ou iniciar novo
if os.path.exists(PROGRESS_FILE):
    with open(PROGRESS_FILE, "r", encoding="utf-8") as file:
        progresso = json.load(file)
else:
    progresso = {}

#  Carregar URLs das especialidades
with open(SPECIALTIES_FILE, "r", encoding="utf-8") as file:
    urls_especialidades = [line.strip() for line in file.readlines()]

#  Se o CSV já existe, carregamos os dados para evitar sobrescrita
if os.path.exists(CSV_FILE):
    df = pd.read_csv(CSV_FILE)
else:
    df = pd.DataFrame(columns=["ID", "Especialidade", "Pergunta", "Resposta", "Avaliação", "Curtidas"])

#  Variáveis auxiliares
dados_temp = []
id_pergunta = df["ID"].max() + 1 if not df.empty else 1

#  Loop para percorrer todas as especialidades
for url_base in urls_especialidades[:]:
    especialidade = url_base.split("/")[-2]

    #  Se a especialidade já foi completamente coletada, pule
    if especialidade in progresso and progresso[especialidade] == -1:
        print(f"✅ Especialidade {especialidade} já foi coletada. Pulando...")
        continue

    print(f"\n Coletando dados de: {especialidade}")

    pagina = progresso.get(especialidade, 1)
    contador_paginas_vazias = 0

    while True:
        url_atual = url_base if pagina == 1 else f"{url_base}/{pagina}"
        print(f"Acessando: {url_atual}")

        try:
            navegador.get(url_atual)
            sleep(random.uniform(5, 15))

            # Captura o HTML da página
            site = BeautifulSoup(navegador.page_source, 'html.parser')

            #  Verifica se a página retornou "Service Temporarily Unavailable"
            if "Service Temporarily Unavailable" in site.text:
                print(f"\n Site temporariamente indisponível na URL: {url_atual}")
                print(" Salvando progresso antes de parar...")

                # Salva progresso antes de encerrar
                progresso[especialidade] = pagina
                with open(PROGRESS_FILE, "w", encoding="utf-8") as file:
                    json.dump(progresso, file, indent=4)

                #  Salvar os dados coletados até agora no CSV antes de sair
                df_novos_dados = pd.DataFrame(dados_temp)
                df_novos_dados.to_csv(CSV_FILE, mode="a", header=not os.path.exists(CSV_FILE), index=False)
                
                print(" Progresso salvo! Rode o código novamente para continuar.")
                navegador.quit()
                exit()

            #  Encontrar perguntas e respostas
            perguntas = site.select("div.containerQuestionAnswers a.questionUser")
            listas_respostas = site.select("ul.listAnswers")

            #  Se não encontrar perguntas, aumentamos o contador de páginas vazias
            if not perguntas:
                contador_paginas_vazias += 1
                if contador_paginas_vazias >= 2:
                    print(f" Nenhuma pergunta encontrada em {contador_paginas_vazias} páginas seguidas. Especialidade concluída.")
                    progresso[especialidade] = -1
                    break
            else:
                contador_paginas_vazias = 0

            for i, pergunta in enumerate(perguntas):
                pergunta_texto = pergunta.get_text(strip=True)
                id_atual = id_pergunta  # Define um ID fixo para a pergunta

                if i < len(listas_respostas):
                    respostas = listas_respostas[i].select("div.answer")
                    blocos_avaliacoes = listas_respostas[i].select("div.rateAnswer")
                    blocos_curtidas = listas_respostas[i].select("div.inputFake.totalGrateful")

                    respostas_coletadas = set()

                    if respostas:
                        for j, resposta in enumerate(respostas):
                            paragrafos = resposta.select("p")
                            resposta_texto = " ".join([p.get_text(strip=True) for p in paragrafos])  # Une parágrafos em uma única resposta

                            if resposta_texto not in respostas_coletadas:
                                respostas_coletadas.add(resposta_texto)

                                # Captura a avaliação associada (se disponível)
                                if j < len(blocos_avaliacoes):
                                    estrelas_preenchidas = len(blocos_avaliacoes[j].select("div.imgStar.star"))
                                else:
                                    estrelas_preenchidas = "Não disponível"

                                # Captura o número de curtidas associadas (se disponível)
                                curtidas = blocos_curtidas[j].get_text(strip=True) if j < len(blocos_curtidas) else "0"

                                # Adiciona cada resposta em uma linha diferente, mantendo o ID da pergunta
                                dados_temp.append({
                                    "ID": id_atual,
                                    "Especialidade": especialidade,
                                    "Pergunta": pergunta_texto,
                                    "Resposta": resposta_texto,
                                    "Avaliação": estrelas_preenchidas,
                                    "Curtidas": curtidas
                                })

                id_pergunta += 1  

            #  Salvar progresso e os dados no CSV a cada página coletada
            progresso[especialidade] = pagina
            with open(PROGRESS_FILE, "w", encoding="utf-8") as file:
                json.dump(progresso, file, indent=4)

            #  Atualiza o CSV com os dados coletados até agora
            df_novos_dados = pd.DataFrame(dados_temp)
            df_novos_dados.to_csv(CSV_FILE, mode="a", header=not os.path.exists(CSV_FILE), index=False)
            dados_temp = []

            pagina += 1  

        except Exception as e:
            print(f" Erro encontrado: {e}")
            print(" Pausando a coleta. Rode o código novamente para continuar.")
            break

navegador.quit()

print("\n Coleta finalizada! Arquivo atualizado com sucesso:", CSV_FILE)
print(" Execute o código novamente para coletar mais dados.")
