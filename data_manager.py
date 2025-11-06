"""
Módulo de gestión de datos para el servidor MCP.
Maneja persistencia en archivos JSON sin dependencias de LLM.
"""
import sys
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

# Configurar logging para stderr (no contaminar stdout)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [DATA_MANAGER] %(levelname)s: %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger(__name__)

# Directorios de datos
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
USERS_DIR = DATA_DIR / "users"
HISTORIAL_DIR = DATA_DIR / "historial"

# Crear directorios si no existen
USERS_DIR.mkdir(parents=True, exist_ok=True)
HISTORIAL_DIR.mkdir(parents=True, exist_ok=True)


# ════════════════════════════════════════════════════════════════════
# GESTIÓN DE USUARIOS
# ════════════════════════════════════════════════════════════════════

def get_user_data(user_id: str) -> Optional[Dict[str, Any]]:
    """
    Carga los datos de un usuario desde JSON.
    
    Args:
        user_id: ID del usuario
        
    Returns:
        Dict con datos del usuario o None si no existe
    """
    user_file = USERS_DIR / f"{user_id}.json"
    
    # Si el usuario no existe, intentar cargar el default
    if not user_file.exists():
        logger.warning(f"Usuario '{user_id}' no encontrado, intentando default")
        user_file = USERS_DIR / "default.json"
        
        if not user_file.exists():
            logger.error(f"No se encontró '{user_id}' ni default.json")
            return None
    
    try:
        with open(user_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            logger.info(f"Datos de '{user_id}' cargados exitosamente")
            return data
    except Exception as e:
        logger.error(f"Error cargando datos de '{user_id}': {e}", exc_info=True)
        return None


# ════════════════════════════════════════════════════════════════════
# GESTIÓN DE HISTORIAL
# ════════════════════════════════════════════════════════════════════

def get_user_history(user_id: str, ultimos_n: int = 7) -> List[Dict[str, Any]]:
    """
    Carga el historial de ejercicios de un usuario.
    
    Args:
        user_id: ID del usuario
        ultimos_n: Numero de registros más recientes a retornar
        
    Returns:
        Lista de registros de ejercicios (más reciente primero)
    """
    history_file = HISTORIAL_DIR / f"{user_id}.json"
    
    if not history_file.exists():
        logger.info(f"No existe historial para '{user_id}'")
        return []
    
    try:
        with open(history_file, "r", encoding="utf-8") as f:
            historial = json.load(f)
        
        # Ordenar por fecha (más reciente primero)
        historial.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        
        # Retornar los ultimos N
        resultado = historial[:ultimos_n]
        logger.info(f"Historial de '{user_id}' cargado: {len(resultado)} registros")
        return resultado
        
    except Exception as e:
        logger.error(f"Error cargando historial de '{user_id}': {e}", exc_info=True)
        return []


def add_exercise_to_history(
    user_id: str,
    ejercicio: str,
    series: int,
    repeticiones: int,
    peso_kg: float
) -> bool:
    """
    Añade un nuevo registro de ejercicio al historial del usuario.
    
    Args:
        user_id: ID del usuario
        ejercicio: Nombre del ejercicio
        series: Numero de series
        repeticiones: Repeticiones por serie
        peso_kg: Peso levantado en kg
        
    Returns:
        True si se guardó exitosamente, False en caso contrario
    """
    history_file = HISTORIAL_DIR / f"{user_id}.json"
    
    # Cargar historial existente o crear lista vacia
    if history_file.exists():
        try:
            with open(history_file, "r", encoding="utf-8") as f:
                historial = json.load(f)
        except json.JSONDecodeError:
            logger.warning(f"Historial de '{user_id}' corrupto, creando nuevo")
            historial = []
    else:
        historial = []
    
    # Crear nuevo registro
    nuevo_registro = {
        "timestamp": datetime.now().isoformat(),
        "user_id": user_id,
        "ejercicio": ejercicio,
        "series": series,
        "repeticiones": repeticiones,
        "peso_kg": peso_kg
    }
    
    # Añadir y guardar
    historial.append(nuevo_registro)
    
    try:
        with open(history_file, "w", encoding="utf-8") as f:
            json.dump(historial, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Ejercicio registrado para '{user_id}': {ejercicio} ({series}x{repeticiones} @ {peso_kg}kg)")
        return True
        
    except Exception as e:
        logger.error(f"Error guardando historial de '{user_id}': {e}", exc_info=True)
        return False


# ════════════════════════════════════════════════════════════════════
# UTILIDADES
# ════════════════════════════════════════════════════════════════════

def get_all_users() -> List[str]:
    """
    Retorna una lista de todos los user_ids disponibles.
    
    Returns:
        Lista de user_ids
    """
    try:
        user_files = USERS_DIR.glob("*.json")
        user_ids = [f.stem for f in user_files if f.stem != "default"]
        logger.info(f"Usuarios disponibles: {user_ids}")
        return user_ids
    except Exception as e:
        logger.error(f"Error listando usuarios: {e}")
        return []