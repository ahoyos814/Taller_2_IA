from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from world.game_state import GameState


def evaluation_function(state: GameState) -> float:
    """
    Evaluation function for non-terminal states of the drone vs. hunters game.

    A good evaluation function can consider multiple factors, such as:
      (a) BFS distance from drone to nearest delivery point (closer is better).
          Uses actual path distance so walls and terrain are respected.
      (b) BFS distance from each hunter to the drone, traversing only normal
          terrain ('.' / ' ').  Hunters blocked by mountains, fog, or storms
          are treated as unreachable (distance = inf) and pose no threat.
      (c) BFS distance to a "safe" position (i.e., a position that is not in the path of any hunter).
      (d) Number of pending deliveries (fewer is better).
      (e) Current score (higher is better).
      (f) Delivery urgency: reward the drone for being close to a delivery it can
          reach strictly before any hunter, so it commits to nearby pickups
          rather than oscillating in place out of excessive hunter fear.
      (g) Adding a revisit penalty can help prevent the drone from getting stuck in cycles.

    Returns a value in [-1000, +1000].

    Tips:
    - Use state.get_drone_position() to get the drone's current (x, y) position.
    - Use state.get_hunter_positions() to get the list of hunter (x, y) positions.
    - Use state.get_pending_deliveries() to get the set of pending delivery (x, y) positions.
    - Use state.get_score() to get the current game score.
    - Use state.get_layout() to get the current layout.
    - Use state.is_win() and state.is_lose() to check terminal states.
    - Use bfs_distance(layout, start, goal, hunter_restricted) from algorithms.utils
      for cached BFS distances. hunter_restricted=True for hunter-only terrain.
    - Use dijkstra(layout, start, goal) from algorithms.utils for cached
      terrain-weighted shortest paths, returning (cost, path).
    - Consider edge cases: no pending deliveries, no hunters nearby.
    - A good evaluation function balances delivery progress with hunter avoidance.
    """
    # ===== REGISTRO DE APOYO CON IA =====
    # VERSION INICIAL:
    # Idea corta del primer intento: usar score como base, penalizar entregas
    # pendientes, acercarse a la entrega mas cercana y alejarse del cazador mas
    # cercano, con un limite final entre -1000 y 1000.
    # PROMPT INICIAL:
    # "Ayudame a construir una heuristica simple para Drone vs Hunters usando
    # score, entregas pendientes, distancias y retorno en rango [-1000, 1000]."
    # PROMPT DE REFINAMIENTO:
    # "Ajustar para que no sea trivial: castigo fuerte si un cazador queda muy
    # cerca, y bono moderado si el dron llega antes que los cazadores a una
    # entrega. Mantener la implementacion clara y defendible."
    # RESULTADO FINAL:
    # La version activa combina score, entregas pendientes, distancia del dron a
    # entregas, distancia de cazadores al dron, castigo por peligro cercano,
    # bono por entrega alcanzable antes que cazadores y clamp final [-1000, 1000].
    # ===== FIN REGISTRO DE APOYO CON IA =====

    from algorithms.utils import bfs_distance

    # Terminales con valores extremos
    if state.is_win():
        return 1000.0
    if state.is_lose():
        return -1000.0

    posicion_dron = state.get_drone_position()
    if posicion_dron is None:
        return -1000.0

    posiciones_cazadores = state.get_hunter_positions()
    entregas_pendientes = state.get_pending_deliveries()
    score_actual = state.get_score()
    layout = state.get_layout()

    valor = 0.0

    # Base: score real del estado
    valor += float(score_actual)

    # Menos entregas pendientes es mejor
    valor -= 70.0 * len(entregas_pendientes)

    # Distancia del dron a la entrega mas cercana
    if entregas_pendientes:
        distancias_entregas = [
            bfs_distance(layout, posicion_dron, entrega, hunter_restricted=False)
            for entrega in entregas_pendientes
        ]
        distancia_min_entrega = min(distancias_entregas)

        if distancia_min_entrega != float("inf"):
            valor += 35.0 / (distancia_min_entrega + 1.0)
        else:
            valor -= 40.0
    else:
        # Si no quedan entregas, el estado ya es muy favorable
        valor += 120.0

    # Distancia de cazadores al dron (entre mas lejos, mejor)
    if posiciones_cazadores:
        distancias_cazadores = [
            bfs_distance(layout, cazador, posicion_dron, hunter_restricted=True)
            for cazador in posiciones_cazadores
        ]

        cazadores_alcanzables = [d for d in distancias_cazadores if d != float("inf")]
        if cazadores_alcanzables:
            distancia_cazador_cercano = min(cazadores_alcanzables)
            promedio_cazadores = sum(cazadores_alcanzables) / len(cazadores_alcanzables)

            valor += 8.0 * min(promedio_cazadores, 8.0)

            # Castigo fuerte por cercania peligrosa
            if distancia_cazador_cercano <= 1:
                valor -= 280.0
            elif distancia_cazador_cercano == 2:
                valor -= 150.0
            elif distancia_cazador_cercano == 3:
                valor -= 70.0
        else:
            # Si los cazadores no pueden llegar por su terreno, menor riesgo
            valor += 40.0

    # Bono moderado si una entrega se alcanza estrictamente antes que cualquier cazador
    if entregas_pendientes and posiciones_cazadores:
        bono_ventaja = 0.0
        for entrega in entregas_pendientes:
            distancia_dron = bfs_distance(
                layout,
                posicion_dron,
                entrega,
                hunter_restricted=False,
            )
            if distancia_dron == float("inf"):
                continue

            mejor_cazador = float("inf")
            for cazador in posiciones_cazadores:
                distancia_cazador = bfs_distance(
                    layout,
                    cazador,
                    entrega,
                    hunter_restricted=True,
                )
                if distancia_cazador < mejor_cazador:
                    mejor_cazador = distancia_cazador

            if distancia_dron < mejor_cazador:
                bono_ventaja = max(bono_ventaja, 80.0 / (distancia_dron + 1.0))

        valor += bono_ventaja

    # Clamp final al rango permitido
    if valor > 1000.0:
        return 1000.0
    if valor < -1000.0:
        return -1000.0
    return valor
