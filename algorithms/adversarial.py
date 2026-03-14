from __future__ import annotations

import random
from typing import TYPE_CHECKING
from abc import ABC, abstractmethod

import algorithms.evaluation as evaluation
from world.game import Agent, Directions

if TYPE_CHECKING:
    from world.game_state import GameState


class MultiAgentSearchAgent(Agent, ABC):
    """
    Base class for multi-agent search agents (Minimax, AlphaBeta, Expectimax).
    """

    def __init__(self, depth: str = "2", _index: int = 0, prob: str = "0.0") -> None:
        self.index = 0  # Drone is always agent 0
        self.depth = int(depth)
        self.prob = float(
            prob
        )  # Probability that each hunter acts randomly (0=greedy, 1=random)
        self.evaluation_function = evaluation.evaluation_function

    @abstractmethod
    def get_action(self, state: GameState) -> Directions | None:
        """
        Returns the best action for the drone from the current GameState.
        """
        pass


class RandomAgent(MultiAgentSearchAgent):
    """
    Agent that chooses a legal action uniformly at random.
    """

    def get_action(self, state: GameState) -> Directions | None:
        """
        Get a random legal action for the drone.
        """
        legal_actions = state.get_legal_actions(self.index)
        return random.choice(legal_actions) if legal_actions else None


class MinimaxAgent(MultiAgentSearchAgent):
    """
    Minimax agent for the drone (MAX) vs hunters (MIN) game.
    """

    def get_action(self, state: GameState) -> Directions | None:
        """
        Returns the best action for the drone using minimax.

        Tips:
        - The game tree alternates: drone (MAX) -> hunter1 (MIN) -> hunter2 (MIN) -> ... -> drone (MAX) -> ...
        - Use self.depth to control the search depth. depth=1 means the drone moves once and each hunter moves once.
        - Use state.get_legal_actions(agent_index) to get legal actions for a specific agent.
        - Use state.generate_successor(agent_index, action) to get the successor state after an action.
        - Use state.is_win() and state.is_lose() to check terminal states.
        - Use state.get_num_agents() to get the total number of agents.
        - Use self.evaluation_function(state) to evaluate leaf/terminal states.
        - The next agent is (agent_index + 1) % num_agents. Depth decreases after all agents have moved (full ply).
        - Return the ACTION (not the value) that maximizes the minimax value for the drone.
        """
        # ===== REGISTRO DE APOYO CON IA =====
        # VERSION INICIAL:
        # Boceto inicial: minimax basico con dron como MAX, cazadores como MIN,
        # corte por terminal/profundidad y seleccion de la accion de mayor valor.
        # PROMPT INICIAL:
        # "Implementar minimax multiagente con varios cazadores, profundidad por
        # ply completo, retorno de accion final y evaluation_function en hojas."
        # PROMPT DE REFINAMIENTO:
        # "Ajustar para que la profundidad solo baje cuando vuelve el dron,
        # despues de que se complete el turno de todos los agentes."
        # RESULTADO FINAL:
        # La version activa deja al dron como MAX y a los cazadores como MIN en
        # capas consecutivas, reduce profundidad al cerrar el turno completo y
        # retorna la mejor accion legal para el dron.
        # ===== FIN REGISTRO DE APOYO CON IA =====

        cantidad_agentes = state.get_num_agents()

        def minimax(estado: GameState, profundidad: int, indice_agente: int) -> float:
            # Caso base: terminal o sin profundidad
            if estado.is_win() or estado.is_lose() or profundidad == 0:
                return self.evaluation_function(estado)

            acciones = estado.get_legal_actions(indice_agente)
            if not acciones:
                return self.evaluation_function(estado)

            siguiente_agente = (indice_agente + 1) % cantidad_agentes
            siguiente_profundidad = (
                profundidad - 1 if siguiente_agente == 0 else profundidad
            )

            # Dron (MAX)
            if indice_agente == 0:
                mejor_valor = float("-inf")
                for accion in acciones:
                    sucesor = estado.generate_successor(indice_agente, accion)
                    valor = minimax(sucesor, siguiente_profundidad, siguiente_agente)
                    mejor_valor = max(mejor_valor, valor)
                return mejor_valor

            # Cazadores (MIN)
            peor_valor = float("inf")
            for accion in acciones:
                sucesor = estado.generate_successor(indice_agente, accion)
                valor = minimax(sucesor, siguiente_profundidad, siguiente_agente)
                peor_valor = min(peor_valor, valor)
            return peor_valor

        acciones_dron = state.get_legal_actions(0)
        if not acciones_dron:
            return None

        mejor_accion: Directions | None = None
        mejor_valor = float("-inf")

        # Elegimos la accion que maximiza el valor minimax
        for accion in acciones_dron:
            sucesor = state.generate_successor(0, accion)
            valor = minimax(
                sucesor,
                self.depth,
                1 % cantidad_agentes,
            )
            if valor > mejor_valor:
                mejor_valor = valor
                mejor_accion = accion

        return mejor_accion


class AlphaBetaAgent(MultiAgentSearchAgent):
    """
    Alpha-Beta pruning agent. Same as Minimax but with alpha-beta pruning.
    MAX node: prune when value > beta (strict).
    MIN node: prune when value < alpha (strict).
    """

    def get_action(self, state: GameState) -> Directions | None:
        """
        Returns the best action for the drone using alpha-beta pruning.

        Tips:
        - Same structure as MinimaxAgent, but with alpha-beta pruning.
        - Alpha: best value MAX can guarantee (initially -inf).
        - Beta: best value MIN can guarantee (initially +inf).
        - MAX node: prune when value > beta (strict inequality, do NOT prune on equality).
        - MIN node: prune when value < alpha (strict inequality, do NOT prune on equality).
        - Update alpha at MAX nodes: alpha = max(alpha, value).
        - Update beta at MIN nodes: beta = min(beta, value).
        - Pass alpha and beta through the recursive calls.
        """
        # ===== REGISTRO DE APOYO CON IA =====
        # VERSION INICIAL:
        # Idea base: misma estructura de minimax multiagente, agregando alpha y
        # beta para podar ramas mientras se mantiene MAX para dron y MIN cazadores.
        # PROMPT INICIAL:
        # "Implementar alpha-beta con la misma estructura multiagente de minimax,
        # retornando accion y conservando profundidad por turno completo."
        # PROMPT DE REFINAMIENTO:
        # "Corregir para respetar poda estricta: MAX poda solo si value > beta,
        # MIN poda solo si value < alpha, y no podar cuando hay igualdad."
        # RESULTADO FINAL:
        # La version activa usa dron=MAX, cazadores=MIN, baja profundidad solo
        # cuando vuelve el dron, propaga alpha/beta en recursion, aplica poda
        # estricta y retorna la mejor accion legal para el dron.
        # ===== FIN REGISTRO DE APOYO CON IA =====

        cantidad_agentes = state.get_num_agents()

        def alpha_beta(
            estado: GameState,
            profundidad: int,
            indice_agente: int,
            alpha: float,
            beta: float,
        ) -> float:
            # Caso base: terminal o sin profundidad
            if estado.is_win() or estado.is_lose() or profundidad == 0:
                return self.evaluation_function(estado)

            acciones = estado.get_legal_actions(indice_agente)
            if not acciones:
                return self.evaluation_function(estado)

            siguiente_agente = (indice_agente + 1) % cantidad_agentes
            siguiente_profundidad = (
                profundidad - 1 if siguiente_agente == 0 else profundidad
            )

            # Dron (MAX)
            if indice_agente == 0:
                valor = float("-inf")
                for accion in acciones:
                    sucesor = estado.generate_successor(indice_agente, accion)
                    valor_hijo = alpha_beta(
                        sucesor,
                        siguiente_profundidad,
                        siguiente_agente,
                        alpha,
                        beta,
                    )
                    valor = max(valor, valor_hijo)

                    # Poda estricta en MAX: value > beta
                    if valor > beta:
                        return valor

                    alpha = max(alpha, valor)
                return valor

            # Cazadores (MIN)
            valor = float("inf")
            for accion in acciones:
                sucesor = estado.generate_successor(indice_agente, accion)
                valor_hijo = alpha_beta(
                    sucesor,
                    siguiente_profundidad,
                    siguiente_agente,
                    alpha,
                    beta,
                )
                valor = min(valor, valor_hijo)

                # Poda estricta en MIN: value < alpha
                if valor < alpha:
                    return valor

                beta = min(beta, valor)
            return valor

        acciones_dron = state.get_legal_actions(0)
        if not acciones_dron:
            return None

        mejor_accion: Directions | None = None
        mejor_valor = float("-inf")
        alpha = float("-inf")
        beta = float("inf")

        # Elegimos la accion que maximiza el valor con poda alfa-beta
        for accion in acciones_dron:
            sucesor = state.generate_successor(0, accion)
            valor = alpha_beta(
                sucesor,
                self.depth,
                1 % cantidad_agentes,
                alpha,
                beta,
            )
            if valor > mejor_valor:
                mejor_valor = valor
                mejor_accion = accion

            alpha = max(alpha, mejor_valor)

        return mejor_accion


class ExpectimaxAgent(MultiAgentSearchAgent):
    """
    Expectimax agent with a mixed hunter model.

    Each hunter acts randomly with probability self.prob and greedily
    (worst-case / MIN) with probability 1 - self.prob.

    * When prob = 0:  behaves like Minimax (hunters always play optimally).
    * When prob = 1:  pure expectimax (hunters always play uniformly at random).
    * When 0 < prob < 1: weighted combination that correctly models the
      actual MixedHunterAgent used at game-play time.

    Chance node formula:
        value = (1 - p) * min(child_values) + p * mean(child_values)
    """

    def get_action(self, state: GameState) -> Directions | None:
        """
        Returns the best action for the drone using expectimax with mixed hunter model.

        Tips:
        - Drone nodes are MAX (same as Minimax).
        - Hunter nodes are CHANCE with mixed model: the hunter acts greedily with
          probability (1 - self.prob) and uniformly at random with probability self.prob.
        - Mixed expected value = (1-p) * min(child_values) + p * mean(child_values).
        - When p=0 this reduces to Minimax; when p=1 it is pure uniform expectimax.
        - Do NOT prune in expectimax (unlike alpha-beta).
        - self.prob is set via the constructor argument prob.
        """
        # TODO: Implement your code here
        return None
