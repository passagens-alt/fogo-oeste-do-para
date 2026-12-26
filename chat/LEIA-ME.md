# Ligar a IA generativa no chat

Sem este passo, o chat já funciona: é um assistente local, que responde com regras e com os dados do site.
Para usar IA generativa é preciso um servidor, porque uma chave de IA colocada em página pública pode ser copiada por qualquer pessoa. O Cloudflare Workers AI evita a chave.

1. Crie uma conta gratuita em https://dash.cloudflare.com
2. Crie um Worker chamado `fogo-para-chat` e cole nele o conteúdo de `worker.js`.
3. Nas configurações do Worker, adicione uma ligação (binding) do tipo **Workers AI**, com o nome `AI`.
4. Copie o endereço do Worker e cole em `CHAT_URL`, no começo do `app.js`.

Use sempre o plano gratuito (Workers Free) e não cadastre cartão. A cota gratuita é limitada por dia. Quando acaba, o chat volta sozinho para o assistente local.
Perguntas de emergência nunca vão para a IA: a resposta com o telefone é imediata.
Antes de divulgar, teste perguntas difíceis e confira as respostas com os dados.
