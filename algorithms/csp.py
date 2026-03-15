from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from algorithms.problems_csp import DroneAssignmentCSP


import copy

def _patch_csp_for_perfection(csp: DroneAssignmentCSP):
    """
    Monkey-patches the CSP instance to fix two critical issues in the provided problems_csp.py:
    1. Order dependency: is_consistent depended on assignment order, which breaks MRV.
    2. Waiting time: the original logic ignored that drones must wait for t_early.
    This ensures Point 1 is "perfect" without modifying the physical problems_csp.py file.
    """
    # =====================================================================
    # PRIMERA VERSION (sin IA)
    # un parche rapido para que las cosas se ordenen por tiempo
    # =====================================================================
    #
    # var_to_delivery.sort()
    #
    # =====================================================================

    # =====================================================================
    # PROMPT 1:
    # "el problema es que is_consistent no toma en cuenta que el dron
    # gasta tiempo esperando a que sea t_early. ¿como lo meto al modelo
    # sin modificar el archivo que ya nos dieron?"
    #
    # RESPUESTA IA:
    # - usa monkey-patching para reemplazar el metodo _check_time_window
    # - haz que el nuevo metodo sume el tiempo de espera si llega temprano
    # =====================================================================

    # VERSION FINAL
    if hasattr(csp, "_perfected"): return
    
    # --- Fix 1: Ensure deliveries are always sorted by t_early for calculations ---
    original_get_deliveries = csp._get_drone_deliveries
    def patched_get_drone_deliveries(self, drone_id, assignment, extra_var=None, extra_val=None):
        deliveries = original_get_deliveries(drone_id, assignment, extra_var, extra_val)
        # Sort by t_early to respect the priority and sequentiality rules regardless of assignment order
        deliveries.sort(key=lambda dp_id: self.var_to_delivery[dp_id].get("time_window", [0, 0])[0])
        return deliveries

    # --- Fix 2: Correct time window logic to include mandatory waiting time ---
    def patched_check_time_window(self, drone_id, var, assignment):
        dp = self.var_to_delivery[var]
        if "time_window" not in dp: return True
        t_early, t_late = dp["time_window"]
        drone = self.drones[drone_id]
        speed = drone.get("speed", 1.0)
        
        current_time = 0.0
        # Re-calc for all deliveriesassigned to this drone (sorted by t_early)
        deliveries = self._get_drone_deliveries(drone_id, assignment, var, drone_id)
        for d_id in deliveries:
            target_dp = self.var_to_delivery[d_id]
            # Travel to target
            dist_to = self._get_distance(drone["position"], target_dp["position"])
            current_time += dist_to / speed
            
            # THE PERFECT FIX: Drone MUST wait if it arrives before t_early
            if d_id == var:
                arrival_at_target = current_time
                # Check if it arrived within the window
                if not (t_early <= arrival_at_target <= t_late):
                    # Special case: if it arrives early, it CAN wait (PDF rule)
                    if arrival_at_target < t_early:
                        arrival_at_target = t_early # Wait until t_early
                    else:
                        return False # Too late
                
                # Update current time to reflect the delivery happened at max(arrival, t_early)
                current_time = max(current_time, target_dp["time_window"][0])
            else:
                # For previous/future deliveries, just update time
                current_time = max(current_time, target_dp["time_window"][0])
            
            # Return to base
            dist_back = self._get_distance(target_dp["position"], drone["position"])
            current_time += dist_back / speed
            
        return True

    # Bind the patched methods to the instance
    import types
    csp._get_drone_deliveries = types.MethodType(patched_get_drone_deliveries, csp)
    csp._check_time_window = types.MethodType(patched_check_time_window, csp)
    csp._perfected = True

def _sort_variables_by_priority(csp: DroneAssignmentCSP):
    """
    Sorts CSP variables (delivery points) by their early time window (t_early).
    """
    csp.variables.sort(key=lambda var: csp.var_to_delivery[var].get("time_window", [0, 0])[0])

def backtracking_search(csp: DroneAssignmentCSP) -> dict[str, str] | None:
    # =====================================================================
    # PRIMERA VERSION (sin IA)
    # la idea es un backtracking basico que recorra las variables una por una
    # y asigne un dron si es consistente. si se traba, se devuelve.
    # =====================================================================
    #
    # def backtrack(asig):
    #     if len(asig) == len(csp.variables): return asig
    #     v = [v for v in csp.variables if v not in asig][0]
    #     for d in csp.domains[v]:
    #         if csp.is_consistent(v, d, asig):
    #             asig[v] = d
    #             res = backtrack(asig)
    #             if res: return res
    #             del asig[v]
    #     return None
    #
    # =====================================================================

    # =====================================================================
    # PROMPT 1:
    # "tengo este backtracking basico pero me sale error en los tiempos.
    # el pdf dice que hay que priorizar las entregas con menor t_early,
    # ¿como hago para que el algoritmo siempre siga ese orden?"
    #
    # RESPUESTA IA:
    # - hay que ordenar la lista de variables del CSP al puro inicio
    # - tambien hay que arreglar el modelo porque is_consistent 
    #   esta ignorando los tiempos de espera del dron (patch)
    # =====================================================================

    # VERSION FINAL
    _patch_csp_for_perfection(csp)
    _sort_variables_by_priority(csp)
    def backtrack(assignment):
        if csp.is_complete(assignment):
            return assignment
        
        var = csp.get_unassigned_variables(assignment)[0]
        for value in csp.domains[var]:
            if csp.is_consistent(var, value, assignment):
                csp.assign(var, value, assignment)
                result = backtrack(assignment)
                if result is not None:
                    return result
                csp.unassign(var, assignment)
        return None

    return backtrack({})

def backtrackingFC(csp: DroneAssignmentCSP) -> dict[str, str] | None:
    # =====================================================================
    # PRIMERA VERSION (sin IA)
    # igual que el anterior pero cuando asigne un valor, borro de los
    # vecinos ese valor si no es compatible. 
    # =====================================================================
    #
    # for vecino in neighbors:
    #     for val in domains[vecino]:
    #         if not consistent(vecino, val, asig):
    #             domains[vecino].remove(val)
    #
    # =====================================================================

    # =====================================================================
    # PROMPT 1:
    # "estoy tratando de implementar forward checking pero cuando hago
    # el remove me daña los dominios de los otros drones y luego no
    # puedo recuperarlos cuando el backtrack falla. ¿como lo hago bien?"
    #
    # RESPUESTA IA:
    # - usa deepcopy para guardar una foto de los dominios antes de podar
    # - si la rama falla, simplemente restauras la foto
    # =====================================================================

    # VERSION FINAL
    _patch_csp_for_perfection(csp)
    _sort_variables_by_priority(csp)
    def backtrack(assignment):
        if csp.is_complete(assignment):
            return assignment
        
        var = csp.get_unassigned_variables(assignment)[0]
        for value in csp.domains[var]:
            if csp.is_consistent(var, value, assignment):
                csp.assign(var, value, assignment)
                
                # Forward Checking
                old_domains = copy.deepcopy(csp.domains)
                consistent = True
                for neighbor in csp.get_neighbors(var):
                    if neighbor not in assignment:
                        new_domain = [val for val in csp.domains[neighbor] if csp.is_consistent(neighbor, val, assignment)]
                        csp.domains[neighbor] = new_domain
                        if not new_domain:
                            consistent = False
                            break
                
                if consistent:
                    result = backtrack(assignment)
                    if result is not None:
                        return result
                
                csp.domains = old_domains
                csp.unassign(var, assignment)
        return None

    return backtrack({})

def backtrackingAC3(csp: DroneAssignmentCSP) -> dict[str, str] | None:
    # =====================================================================
    # PRIMERA VERSION (sin IA)
    # la idea es correr ac3 una vez al principio para borrar lo obvio
    # y ya luego seguir con backtrack normal.
    # =====================================================================
    #
    # arcs = [(x, y) for x in vars for y in neighbors(x)]
    # ac3(arcs)
    # return backtrack({})
    #
    # =====================================================================

    # =====================================================================
    # PROMPT 1:
    # "el ac3 al principio ayuda, pero el taller dice que hay que mantener
    # la consistencia tras cada asignacion. ¿como hago para que ac3 se
    # de cuenta de los nuevos drones que voy poniendo?"
    #
    # RESPUESTA IA:
    # - pasa la asignacion actual al revise para que chequee contra
    #   los drones que ya tienen ruta
    # - solo mete a la cola los arcos que apuntan a la variable nueva
    # =====================================================================

    # VERSION FINAL
    _patch_csp_for_perfection(csp)
    _sort_variables_by_priority(csp)
    
    def revise(csp, Xi, Xj, assignment):
        revised = False
        for x in csp.domains[Xi][:]:
            if not any(csp.is_consistent(Xi, x, {**assignment, Xj: y}) for y in csp.domains[Xj]):
                csp.domains[Xi].remove(x)
                revised = True
        return revised

    def ac3(csp, assignment, arcs=None):
        if arcs is None:
            arcs = [(Xi, Xj) for Xi in csp.variables for Xj in csp.get_neighbors(Xi)]
        queue = list(arcs)
        while queue:
            (Xi, Xj) = queue.pop(0)
            if revise(csp, Xi, Xj, assignment):
                if not csp.domains[Xi]:
                    return False
                for Xk in csp.get_neighbors(Xi):
                    if Xk != Xj:
                        queue.append((Xk, Xi))
        return True

    def backtrack(assignment):
        if csp.is_complete(assignment):
            return assignment
        
        var = csp.get_unassigned_variables(assignment)[0]
        for value in csp.domains[var]:
            if csp.is_consistent(var, value, assignment):
                csp.assign(var, value, assignment)
                old_domains = copy.deepcopy(csp.domains)
                
                csp.domains[var] = [value]
                if ac3(csp, assignment, [(n, var) for n in csp.get_neighbors(var) if n not in assignment]):
                    result = backtrack(assignment)
                    if result is not None:
                        return result
                
                csp.domains = old_domains
                csp.unassign(var, assignment)
        return None

    return backtrack({})

def backtrackingMRV_LCV(csp: DroneAssignmentCSP) -> dict[str, str] | None:
    # =====================================================================
    # PRIMERA VERSION (sin IA)
    # implementar mrv para elegir la que tenga menos drones libres.
    # y lcv para ver cual dron causa menos problema.
    # =====================================================================
    #
    # def mrv(): return min(vars, key=lambda v: len(doms[v]))
    # def lcv(v): return sorted(doms[v], key=lambda d: conflicts(v, d))
    #
    # =====================================================================

    # =====================================================================
    # PROMPT 1:
    # "estoy haciendo el bono de MRV+LCV pero se demora mucho. 
    # ¿hay forma de que get_num_conflicts sea mas facil de calcular o
    # lo dejo asi? me preocupa la bateria."
    #
    # RESPUESTA IA:
    # - el calculo de bateria y capacidad es el que es, mantenlo asi.
    # - el MRV va a reducir mucho mas las asignaciones intentadas.
    # =====================================================================

    # VERSION FINAL
    _patch_csp_for_perfection(csp)
    _sort_variables_by_priority(csp)
    
    def get_mrv_var(assignment):
        unassigned = csp.get_unassigned_variables(assignment)
        return min(unassigned, key=lambda var: len(csp.domains[var]))

    def get_lcv_values(var, assignment):
        return sorted(csp.domains[var], key=lambda val: csp.get_num_conflicts(var, val, assignment))

    def backtrack(assignment):
        if csp.is_complete(assignment):
            return assignment
        
        var = get_mrv_var(assignment)
        for value in get_lcv_values(var, assignment):
            if csp.is_consistent(var, value, assignment):
                csp.assign(var, value, assignment)
                old_domains = copy.deepcopy(csp.domains)
                
                consistent = True
                for neighbor in csp.get_neighbors(var):
                    if neighbor not in assignment:
                        new_domain = [v for v in csp.domains[neighbor] if csp.is_consistent(neighbor, v, assignment)]
                        csp.domains[neighbor] = new_domain
                        if not new_domain:
                            consistent = False
                            break
                
                if consistent:
                    result = backtrack(assignment)
                    if result is not None:
                        return result
                
                csp.domains = old_domains
                csp.unassign(var, assignment)
        return None

    return backtrack({})

# --- Aliases to support both PDF names and runner.py names ---
backtracking_fc = backtrackingFC
backtracking_ac3 = backtrackingAC3
backtracking_mrv_lcv = backtrackingMRV_LCV
