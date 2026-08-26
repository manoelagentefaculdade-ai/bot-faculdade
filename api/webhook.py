import os
import io
import requests
from flask import Flask, request, jsonify
import google.generativeai as genai
from PIL import Image

app = Flask(__name__)

# Pegando as chaves configuradas na Vercel
TELEGRAM_TOKEN = os.environ.get('8516903663:AAFN5dHDuwzA_s3BSgOKW6Fiu-ptmY5IWkM')
GEMINI_API_KEY = os.environ.get('AQ.Ab8RN6LMxuTZLkYqHeEn8GIqfE9FttSfLiftwtrC6Sk3CIwCcA')
TELEGRAM_API_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"

# Configurando o Gemini (Modelo Flash: rápido e ótimo para imagens)
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-1.5-flash')

def enviar_mensagem_telegram(chat_id, texto):
    """Envia uma mensagem de texto de volta para o usuário no Telegram."""
    url = f"{TELEGRAM_API_URL}/sendMessage"
    payload = {'chat_id': chat_id, 'text': texto, 'parse_mode': 'Markdown'}
    requests.post(url, json=payload)

def baixar_imagem_telegram(file_id):
    """Pede para o Telegram o link da imagem e faz o download para enviar ao Gemini."""
    file_info_url = f"{TELEGRAM_API_URL}/getFile?file_id={file_id}"
    file_info = requests.get(file_info_url).json()
    
    if not file_info.get('ok'):
        raise Exception("Erro ao buscar informações do arquivo no Telegram.")
        
    file_path = file_info['result']['file_path']
    download_url = f"https://api.telegram.org/file/bot{TELEGRAM_TOKEN}/{file_path}"
    
    resposta = requests.get(download_url)
    # Abre a imagem em memória usando o Pillow (PIL)
    imagem = Image.open(io.BytesIO(resposta.content))
    return imagem

# A Vercel vai rotear os acessos para esta função
@app.route('/api/webhook', methods=['POST', 'GET'])
def webhook():
    if request.method == 'GET':
        return "O bot está online e respirando!", 200

    # Recebe os dados do Telegram
    dados = request.json
    if not dados or 'message' not in dados:
        return jsonify({'status': 'ok'}) # Ignora edições de mensagem ou ações irrelevantes

    mensagem = dados['message']
    chat_id = mensagem['chat']['id']

    # SE O USUÁRIO MANDOU UMA FOTO
    if 'photo' in mensagem:
        # Avisa que está pensando para diminuir a ansiedade
        enviar_mensagem_telegram(chat_id, "👀 Estou analisando a questão, só um momento...")

        try:
            # O Telegram manda várias resoluções. Pegamos a última (maior qualidade)
            file_id = mensagem['photo'][-1]['file_id']
            imagem_questao = baixar_imagem_telegram(file_id)

            # O Prompt - Aqui definimos como o Gemini vai se comportar
            prompt = (
                "Você é um professor particular extremamente didático e encorajador, focado "
                "em concursos públicos brasileiros. Seu aluno acabou de enviar a foto desta questão.\n\n"
                "Sua tarefa:\n"
                "1. Leia a questão na imagem.\n"
                "2. Identifique de qual matéria ela se trata.\n"
                "3. Dê a resposta correta de forma direta.\n"
                "4. Explique o motivo da resposta passo a passo usando a lei/teoria aplicável.\n"
                "5. Se houver alguma pegadinha clássica da banca organizadora, alerte o aluno."
            )

            # Envia a foto e o texto para o Gemini
            resposta_gemini = model.generate_content([prompt, imagem_questao])
            
            # Devolve a explicação
            enviar_mensagem_telegram(chat_id, resposta_gemini.text)

        except Exception as erro:
            print(f"Erro: {erro}")
            enviar_mensagem_telegram(chat_id, "Putz, deu um pequeno erro ao tentar ler essa imagem. Tente tirar a foto com um pouco mais de luz ou nitidez!")

    # SE O USUÁRIO MANDOU SÓ TEXTO
    elif 'text' in mensagem:
        texto = mensagem['text']
        if texto == '/start':
            boas_vindas = "Olá! 👋 Eu sou seu assistente de estudos para concursos. Mande a **foto** de qualquer questão ou simulado e eu te explico o gabarito passo a passo!"
            enviar_mensagem_telegram(chat_id, boas_vindas)
        else:
            enviar_mensagem_telegram(chat_id, "Por favor, me mande a **FOTO** da questão. Como professor, sou ótimo com imagens, mas textos avulsos me confundem um pouco ainda! 😅")

    # É obrigatório responder 200 OK rápido, senão o Telegram fica reenviando a mensagem
    return jsonify({'status': 'ok'})
