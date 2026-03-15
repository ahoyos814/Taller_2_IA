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
        # La idea inicial era una version minimax mas basica, algo asi:
        # def minimax(estado, profundidad, agente):
        #     if profundidad == 0 or estado terminal:
        #         return evaluacion
        #     if agente == 0:
        #         return max(hijos)
        #     return min(hijos)
        #
        # Luego tocaba escoger la accion del dron con el mejor valor. Esa idea ya
        # iba bien, pero todavia faltaba dejar claro como manejar varios cazadores.
        # PROMPT INICIAL:
        # "Necesito hacer minimax para el dron y varios cazadores. Quiero algo
        # claro, sin ponerlo raro, y que al final me devuelva la accion del dron,
        # no solo el numero. Tambien que use la evaluation_function en las hojas."
        # PROMPT DE REFINAMIENTO:
        # "Ojo con la profundidad: que no baje en cada agente sino solo cuando se
        # complete el turno entero y vuelva otra vez al dron. Revisemos eso para
        # que quede bien con varios cazadores."
        # RESULTADO FINAL:
        # La version activa deja al dron como MAX, a todos los cazadores como MIN,
        # pasa por varias capas MIN si hay varios cazadores, baja la profundidad
        # solo cuando vuelve el dron y retorna la mejor accion legal encontrada.
        # ===== FIN REGISTRO DE APOYO CON IA =====

        # --- Conteo de agentes ---
        # Se obtiene el numero total de agentes (dron + cazadores) para saber
        # cuantos turnos hay en cada capa del arbol antes de bajar profundidad
        cantidad_agentes = state.get_num_agents()

        def minimax(estado: GameState, profundidad: int, indice_agente: int) -> float:

            # --- Caso base ---
            # Se verifica si el estado es terminal (victoria/derrota) o si se
            # agoto la profundidad disponible; en cualquier caso se evalua
            # directamente con la funcion heuristica
            if estado.is_win() or estado.is_lose() or profundidad == 0:
                return self.evaluation_function(estado)

            acciones = estado.get_legal_actions(indice_agente)
            if not acciones:
                return self.evaluation_function(estado)

            # --- Gestion del turno y la profundidad ---
            # Se determina quien mueve despues usando modulo sobre el total de
            # agentes. La profundidad solo se reduce cuando el siguiente agente
            # es el dron (indice 0), es decir, cuando se completa un ply completo
            siguiente_agente = (indice_agente + 1) % cantidad_agentes
            siguiente_profundidad = (
                profundidad - 1 if siguiente_agente == 0 else profundidad
            )

            # --- Nodo MAX: turno del dron ---
            # Se recorren todas las acciones legales del dron y se queda con
            # la que produce el mayor valor recursivo
            if indice_agente == 0:
                mejor_valor = float("-inf")
                for accion in acciones:
                    sucesor = estado.generate_successor(indice_agente, accion)
                    valor = minimax(sucesor, siguiente_profundidad, siguiente_agente)
                    mejor_valor = max(mejor_valor, valor)
                return mejor_valor

            # --- Nodo MIN: turno de un cazador ---
            # Se recorren las acciones del cazador y se queda con la que produce
            # el menor valor, ya que el cazador juega en contra del dron
            peor_valor = float("inf")
            for accion in acciones:
                sucesor = estado.generate_successor(indice_agente, accion)
                valor = minimax(sucesor, siguiente_profundidad, siguiente_agente)
                peor_valor = min(peor_valor, valor)
            return peor_valor

        # --- Seleccion de la mejor accion en la raiz ---
        # Se obtienen las acciones legales del dron en el estado actual y se
        # evalua cada una con minimax; se retorna la que maximiza el resultado
        acciones_dron = state.get_legal_actions(0)
        if not acciones_dron:
            return None

        mejor_accion: Directions | None = None
        mejor_valor = float("-inf")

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
        # El primer borrador fue pensar alpha-beta como el mismo minimax pero con
        # dos parametros extra, mas o menos asi:
        # def alpha_beta(estado, profundidad, agente, alpha, beta):
        #     if profundidad == 0 or estado terminal:
        #         return evaluacion
        #     if agente == 0:
        #         actualizar alpha y revisar poda
        #     else:
        #         actualizar beta y revisar poda
        #
        # Esa base servia, pero habia que aterrizar bien las condiciones de poda.
        # PROMPT INICIAL:
        # "Ahora quiero alpha-beta, pero con la misma idea multiagente del
        # minimax que ya tenia. Que se entienda facil, que use alpha y beta y que
        # al final siga devolviendo la mejor accion del dron."
        # PROMPT DE REFINAMIENTO:
        # "Revisemos bien la poda porque aqui si importa el detalle: en este
        # taller me piden poda estricta, o sea MAX poda solo si value > beta y
        # MIN solo si value < alpha, sin cortar cuando hay igualdad."
        # RESULTADO FINAL:
        # La version activa mantiene dron como MAX y cazadores como MIN, baja la
        # profundidad solo cuando vuelve el dron, va pasando alpha y beta en toda
        # la recursion, aplica poda estricta y al final retorna la mejor accion.
        # ===== FIN REGISTRO DE APOYO CON IA =====

        # --- Conteo de agentes ---
        # Se obtiene el total de agentes igual que en minimax, para manejar el
        # turno rotativo entre dron y cazadores dentro del arbol
        cantidad_agentes = state.get_num_agents()

        def alpha_beta(
            estado: GameState,
            profundidad: int,
            indice_agente: int,
            alpha: float,
            beta: float,
        ) -> float:

            # --- Caso base ---
            # Se evalua directamente si el estado es terminal o si se llego
            # al limite de profundidad; el comportamiento es igual que en minimax
            if estado.is_win() or estado.is_lose() or profundidad == 0:
                return self.evaluation_function(estado)

            acciones = estado.get_legal_actions(indice_agente)
            if not acciones:
                return self.evaluation_function(estado)

            # --- Gestion del turno y la profundidad ---
            # Se aplica el mismo calculo rotativo que en minimax: la profundidad
            # baja unicamente cuando se completa un ply (se vuelve al dron)
            siguiente_agente = (indice_agente + 1) % cantidad_agentes
            siguiente_profundidad = (
                profundidad - 1 if siguiente_agente == 0 else profundidad
            )

            # --- Nodo MAX: turno del dron con actualizacion de alpha ---
            # Se recorren los hijos del dron; despues de cada uno se actualiza
            # alpha con el mejor valor encontrado hasta el momento.
            # Si el valor supera beta, se poda (el MIN de arriba ya tiene algo
            # mejor y nunca elegira este camino)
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

                    if valor > beta:
                        return valor  # poda: rama descartada por el MIN superior

                    alpha = max(alpha, valor)
                return valor

            # --- Nodo MIN: turno de un cazador con actualizacion de beta ---
            # Se recorren los hijos del cazador; despues de cada uno se actualiza
            # beta con el peor valor encontrado para el dron.
            # Si el valor cae por debajo de alpha, se poda (el MAX de arriba ya
            # tiene algo mejor y nunca elegira este camino)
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

                if valor < alpha:
                    return valor  # poda: rama descartada por el MAX superior

                beta = min(beta, valor)
            return valor

        # --- Seleccion de la mejor accion en la raiz ---
        # Se inicializan alpha y beta con sus valores extremos y se evalua
        # cada accion del dron; se actualiza alpha a medida que se encuentran
        # mejores opciones, lo que permite podar ramas en llamadas posteriores
        acciones_dron = state.get_legal_actions(0)
        if not acciones_dron:
            return None

        mejor_accion: Directions | None = None
        mejor_valor = float("-inf")
        alpha = float("-inf")
        beta = float("inf")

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

            # Se actualiza alpha con la mejor accion encontrada hasta el momento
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
        
        def expectimax(estado: GameState, indice_agente: int, profundidad: int) -> float:
            # Estado terminal: ganar o perder
            if estado.is_win() or estado.is_lose():
                return self.evaluation_function(estado)

            num_agentes = estado.get_num_agents()

            # Cuando todos los agentes han movido, se reduce la profundidad
            if indice_agente == num_agentes:
                indice_agente = 0
                profundidad -= 1

            # Se alcanzó la profundidad máxima: evaluar estado
            if profundidad == 0:
                return self.evaluation_function(estado)

            acciones_legales = estado.get_legal_actions(indice_agente)
            if not acciones_legales:
                return self.evaluation_function(estado)

            sucesores = [
                estado.generate_successor(indice_agente, accion)
                for accion in acciones_legales
            ]
            valores_hijos = [
                expectimax(s, indice_agente + 1, profundidad) for s in sucesores
            ]

            if indice_agente == 0:
                # Nodo del dron: MAX
                return max(valores_hijos)
            else:
                # Nodo del cazador: AZAR con modelo mixto
                p = self.prob
                valor_codicioso = min(valores_hijos)      # cazador actúa óptimamente
                valor_aleatorio = sum(valores_hijos) / len(valores_hijos)  # cazador actúa al azar
                return (1 - p) * valor_codicioso + p * valor_aleatorio

        acciones_legales = state.get_legal_actions(self.index)
        if not acciones_legales:
            return None

        # Elegir la acción que maximiza el valor expectimax
        mejor_accion = max(
            acciones_legales,
            key=lambda accion: expectimax(
                state.generate_successor(self.index, accion), 1, self.depth
            ),
        )
        return mejor_accion

