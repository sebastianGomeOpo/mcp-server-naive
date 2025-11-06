"""
Definición de las herramientas (tools) del servidor MCP.
Cada herramienta tiene su lógica de negocio y validación Pydantic.
"""
import sys
import logging
from pydantic import BaseModel, Field
from typing import Dict, Any, Callable

import data_manager

# Configurar logging para stderr
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [TOOLS] %(levelname)s: %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════════
# MODELOS PYDANTIC PARA VALIDACIÓN DE ARGUMENTOS
# ════════════════════════════════════════════════════════════════════

class RegistrarEjercicioArgs(BaseModel):
    """Argumentos para registrar_ejercicio"""
    user_id: str = Field(..., description="ID del usuario")
    ejercicio: str = Field(..., description="Nombre del ejercicio")
    series: int = Field(..., ge=1, le=20, description="Numero de series (1-20)")
    repeticiones: int = Field(..., ge=1, le=100, description="Repeticiones por serie (1-100)")
    peso_kg: float = Field(..., ge=0, description="Peso en kg (>=0)")


class ConsultarHistorialArgs(BaseModel):
    """Argumentos para consultar_historial"""
    user_id: str = Field(..., description="ID del usuario")
    ultimos_n: int = Field(7, ge=1, le=50, description="Numero de registros a retornar (1-50)")


class Calcular1RMArgs(BaseModel):
    """Argumentos para calcular_1rm"""
    peso: float = Field(..., gt=0, description="Peso levantado en kg (>0)")
    repeticiones: int = Field(..., ge=1, le=12, description="Repeticiones completadas (1-12)")


class EstadisticasUsuarioArgs(BaseModel):
    """Argumentos para estadisticas_usuario"""
    user_id: str = Field(..., description="ID del usuario")


# ════════════════════════════════════════════════════════════════════
# IMPLEMENTACIÓN DE LAS HERRAMIENTAS
# ════════════════════════════════════════════════════════════════════

def registrar_ejercicio(args: Dict[str, Any]) -> str:
    """
    Registra un ejercicio completado por el usuario.
    
    Args:
        args: Dict con user_id, ejercicio, series, repeticiones, peso_kg
        
    Returns:
        Mensaje de éxito o error
    """
    try:
        # Validar argumentos con Pydantic
        data = RegistrarEjercicioArgs(**args)
        
        # Intentar guardar en la base de datos
        success = data_manager.add_exercise_to_history(
            user_id=data.user_id,
            ejercicio=data.ejercicio,
            series=data.series,
            repeticiones=data.repeticiones,
            peso_kg=data.peso_kg
        )
        
        if success:
            return (
                f" Registrado: {data.ejercicio} - "
                f"{data.series}x{data.repeticiones} @ {data.peso_kg}kg "
                f"para {data.user_id}"
            )
        else:
            return " Error: No se pudo guardar el registro en el archivo JSON."
            
    except Exception as e:
        logger.error(f"Error en registrar_ejercicio: {e}", exc_info=True)
        return f" Error de validación o ejecución: {e}"


def consultar_historial(args: Dict[str, Any]) -> str:
    """
    Consulta el historial reciente de ejercicios del usuario.
    
    Args:
        args: Dict con user_id y opcionalmente ultimos_n
        
    Returns:
        Historial formateado o mensaje si está vacio
    """
    try:
        # Validar argumentos
        data = ConsultarHistorialArgs(**args)
        
        # Obtener historial
        historial = data_manager.get_user_history(
            user_id=data.user_id,
            ultimos_n=data.ultimos_n
        )
        
        if not historial:
            return f" No hay historial de entrenamiento reciente para {data.user_id}."
        
        # Formatear respuesta
        respuesta = f" ultimos {len(historial)} entrenamientos de {data.user_id}:\n\n"
        
        for i, item in enumerate(historial, 1):
            fecha = item.get('timestamp', 'N/A').split('T')[0]
            ejercicio = item.get('ejercicio', 'N/A')
            series = item.get('series', 'N/A')
            reps = item.get('repeticiones', 'N/A')
            peso = item.get('peso_kg', 'N/A')
            
            respuesta += f"{i}. {fecha}: {ejercicio} ({series}x{reps} @ {peso}kg)\n"
        
        return respuesta.strip()
        
    except Exception as e:
        logger.error(f"Error en consultar_historial: {e}", exc_info=True)
        return f" Error de validación o ejecución: {e}"


def calcular_1rm(args: Dict[str, Any]) -> str:
    """
    Calcula el 1RM (Repetición Máxima) estimado usando la fórmula de Epley.
    
    Args:
        args: Dict con peso y repeticiones
        
    Returns:
        1RM estimado o mensaje de error
    """
    try:
        # Validar argumentos
        data = Calcular1RMArgs(**args)
        
        # Validación adicional de rango
        if data.repeticiones < 1 or data.repeticiones > 12:
            return " Error: El cálculo de 1RM solo es fiable para 1-12 repeticiones."
        
        if data.peso <= 0:
            return " Error: El peso debe ser positivo."
        
        # Fórmula de Epley: 1RM = peso × (1 + repeticiones/30)
        rm_estimado = data.peso * (1 + (data.repeticiones / 30.0))
        
        return (
            f" 1RM Estimado (Fórmula Epley):\n"
            f"   Peso: {data.peso}kg × {data.repeticiones} reps\n"
            f"   Resultado: {rm_estimado:.2f}kg"
        )
        
    except Exception as e:
        logger.error(f"Error en calcular_1rm: {e}", exc_info=True)
        return f" Error de validación o ejecución: {e}"


def estadisticas_usuario(args: Dict[str, Any]) -> str:
    """
    Devuelve las estadisticas y perfil del usuario.
    
    Args:
        args: Dict con user_id
        
    Returns:
        Estadisticas formateadas o mensaje de error
    """
    try:
        # Validar argumentos
        data = EstadisticasUsuarioArgs(**args)
        
        # Obtener datos del usuario
        user_data = data_manager.get_user_data(data.user_id)
        
        if not user_data:
            return f" Error: Usuario {data.user_id} no encontrado."
        
        # Formatear respuesta
        respuesta = f" Perfil de {user_data.get('name', data.user_id)}:\n\n"
        respuesta += f"• Nivel: {user_data.get('level', 'N/A')}\n"
        respuesta += f"• Objetivo: {user_data.get('objetivo', 'N/A')}\n"
        respuesta += f"• Entrenamientos Totales: {user_data.get('workout_count', 0)}\n"
        respuesta += f"• Frecuencia Semanal: {user_data.get('frecuencia_semanal', 'N/A')} dias\n"
        
        # Restricciones
        restricciones = user_data.get('restricciones', [])
        if restricciones:
            respuesta += f"• Restricciones: {', '.join(restricciones)}\n"
        else:
            respuesta += "• Restricciones: Ninguna\n"
        
        # Ejercicios favoritos
        favoritos = user_data.get('ejercicios_favoritos', [])
        if favoritos:
            respuesta += f"• Ejercicios Favoritos: {', '.join(favoritos)}"
        
        return respuesta
        
    except Exception as e:
        logger.error(f"Error en estadisticas_usuario: {e}", exc_info=True)
        return f" Error de validación o ejecución: {e}"


# ════════════════════════════════════════════════════════════════════
# REGISTRO CENTRAL DE HERRAMIENTAS
# ════════════════════════════════════════════════════════════════════

TOOL_REGISTRY: Dict[str, Callable[[Dict[str, Any]], str]] = {
    "registrar_ejercicio": registrar_ejercicio,
    "consultar_historial": consultar_historial,
    "calcular_1rm": calcular_1rm,
    "estadisticas_usuario": estadisticas_usuario,
}


def call_tool(tool_name: str, arguments: Dict[str, Any]) -> str:
    """
    Punto de entrada unico para llamar a las herramientas.
    
    Args:
        tool_name: Nombre de la herramienta a ejecutar
        arguments: Argumentos para la herramienta
        
    Returns:
        Resultado de la herramienta como string
        
    Raises:
        ValueError: Si la herramienta no existe
    """
    logger.info(f"Llamada a herramienta: {tool_name} con args: {arguments}")
    
    if tool_name not in TOOL_REGISTRY:
        logger.warning(f"Herramienta no encontrada: {tool_name}")
        raise ValueError(f"Tool '{tool_name}' no encontrada. Disponibles: {list(TOOL_REGISTRY.keys())}")
    
    tool_function = TOOL_REGISTRY[tool_name]
    return tool_function(arguments)


def list_available_tools() -> list:
    """
    Retorna la lista de herramientas disponibles.
    
    Returns:
        Lista de nombres de herramientas
    """
    return list(TOOL_REGISTRY.keys())