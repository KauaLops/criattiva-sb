class DomainError(Exception):
    """Erro de regra de negócio com mensagem pronta para o usuário.

    Os serviços lançam este erro sem depender do FastAPI; o tratador global em main.py
    o converte na resposta padrão {"error": mensagem} com o status informado.
    """

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
