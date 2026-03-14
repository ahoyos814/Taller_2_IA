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
    # Al principio pense una heuristica mucho mas simple, algo por este estilo:
    # valor = state.get_score()
    # valor -= 50 * len(state.get_pending_deliveries())
    # valor += 10 / (distancia_entrega + 1)
    # valor -= 15 / (distancia_cazador + 1)
    # return max(-1000, min(1000, valor))
    # Esa version servia como borrador, pero se quedaba corta porque miraba muy
    # pocas cosas y podia hacer que el dron jugara con demasiado miedo o muy plano.
    # PROMPT INICIAL:
    # "Tengo que hacer la heuristic de Drone vs Cazadores y quiero algo sencillo,
    # no rebuscado. Ayudame a mezclar score, entregas pendientes, cercania a las
    # entregas y peligro de los cazadores, pero que quede entendible."
    # PROMPT DE REFINAMIENTO:
    # "Probemos algo un poquito mejor porque la idea inicial esta muy basica.
    # Quiero castigar fuerte cuando un cazador quede muy cerca y tambien premiar
    # si hay una entrega a la que el dron llega antes que cualquier cazador.
    # Que se sienta natural y no se quede oscilando por puro miedo."
    # RESULTADO FINAL:
    # La version que quedo activa usa el score como base, resta por entregas
    # pendientes, mira la entrega mas cercana con BFS, revisa que tan lejos estan
    # los cazadores del dron, castiga peligro cercano, suma un bono si una entrega
    # se puede alcanzar antes que los cazadores y al final limita el valor entre
    # -1000 y 1000.
    # ===== FIN REGISTRO DE APOYO CON IA =====

    from algorithms.utils import bfs_distance

    # Se verifica si el juego ya termino para retornar directo los extremos del rango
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

    # Se toma el score acumulado como base, ya que refleja las entregas hechas
    # y la penalidad por turno que el juego aplica automaticamente
    valor += float(score_actual)

    # Se penaliza cada entrega pendiente porque representa trabajo que falta.
    # Se probaron valores como 50 y 80 y se llego a 60 como punto de equilibrio:
    # lo suficiente para que haya urgencia sin que el dron se vuelva imprudente
    valor -= 60.0 * len(entregas_pendientes)

    # Se calcula la distancia BFS del dron a la entrega mas cercana para respetar
    # paredes y terreno real. Si no existe ruta posible, se aplica una penalidad
    if entregas_pendientes:
        distancias_entregas = [
            bfs_distance(layout, posicion_dron, entrega, hunter_restricted=False)
            for entrega in entregas_pendientes
        ]
        distancia_min_entrega = min(distancias_entregas)

        # Se usa 40 / (dist + 1) para que el puntaje baje con la distancia:
        # dist=0 da 40, dist=3 da 10, asi se premia estar cerca sin exagerar
        if distancia_min_entrega != float("inf"):
            valor += 40.0 / (distancia_min_entrega + 1.0)
        else:
            # Si la entrega no es alcanzable se descuenta un poco del valor
            valor -= 25.0
    else:
        # Sin entregas pendientes se considera que la mision esta cumplida
        valor += 100.0

    # Se evalua la amenaza de cada cazador con BFS restringido a su terreno.
    # Con hunter_restricted=True se simula que los cazadores no pueden cruzar
    # niebla, montanas ni tormentas, igual que ocurre en el juego real
    if posiciones_cazadores:
        distancias_cazadores = [
            bfs_distance(layout, cazador, posicion_dron, hunter_restricted=True)
            for cazador in posiciones_cazadores
        ]

        cazadores_alcanzables = [d for d in distancias_cazadores if d != float("inf")]
        if cazadores_alcanzables:
            distancia_cazador_cercano = min(cazadores_alcanzables)
            promedio_cazadores = sum(cazadores_alcanzables) / len(cazadores_alcanzables)

            # Se suma el promedio de distancias para capturar que tan rodeado
            # esta el dron en general. Se limita a 10 para no inflar el valor
            valor += 9.0 * min(promedio_cazadores, 10.0)

            # Se aplican penalidades segun la distancia al cazador mas cercano.
            # Distancia 1 es peligro inmediato, 2 y 3 son zonas de alerta.
            # Los valores se ajustaron probando distintos layouts hasta que
            # el dron reaccionara bien sin caer en panico innecesario
            if distancia_cazador_cercano <= 1:
                valor -= 300.0
            elif distancia_cazador_cercano == 2:
                valor -= 160.0
            elif distancia_cazador_cercano == 3:
                valor -= 75.0
        else:
            # Si ningun cazador puede alcanzar al dron por su terreno, se suma
            # un bono pequeño porque la amenaza real es baja en ese estado
            valor += 35.0

    # Se calcula un bono de ventaja si hay una entrega a la que el dron llega
    # antes que cualquier cazador. Esto evita que el dron se paralice por miedo
    # cuando en realidad tiene una ruta libre hacia un objetivo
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

            # Se busca el cazador que mas rapido podria llegar a esa entrega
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

            # Solo se premia si el dron llega estrictamente antes, sin empates
            if distancia_dron < mejor_cazador:
                bono_ventaja = max(bono_ventaja, 65.0 / (distancia_dron + 1.0))

        valor += bono_ventaja

    # Se limita el resultado al rango permitido [-1000, 1000]
    return max(-1000.0, min(1000.0, valor))
