import collections
import threading

ESTACOES = ('spec', 'caixa', 'card', 'codigo', 'aceite', 'revisao', 'suite', 'jano')

class EsteiraFilas:
    def __init__(self) -> None:
        self.fila = {estacao: collections.deque() for estacao in ESTACOES}
        self.lock = threading.Lock()

    def empilhar(self, estacao: str, card_id: str) -> None:
        if estacao not in ESTACOES:
            raise ValueError("Estação inválida")
        if not card_id.strip():
            raise ValueError("card_id não pode ser vazio")
        with self.lock:
            self.fila[estacao].append(card_id)

    def retirar(self, estacao: str) -> str | None:
        if estacao not in ESTACOES:
            raise ValueError("Estação inválida")
        with self.lock:
            return self.fila[estacao].popleft() if self.fila[estacao] else None

    def tamanho(self, estacao: str) -> int:
        if estacao not in ESTACOES:
            raise ValueError("Estação inválida")
        with self.lock:
            return len(self.fila[estacao])
