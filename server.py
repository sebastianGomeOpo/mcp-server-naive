"""
Servidor MCP (Model-Context-Protocol) "Tonto".
Se comunica via stdio usando JSON-RPC 2.0.
NO usa LLMs ni API keys.

Protocolo:
- Lee lineas JSON de stdin
- Procesa solicitudes segun JSON-RPC 2.0
- Escribe respuestas JSON a stdout
- Logs van a stderr

Uso:
    python server.py
"""
import sys
import json
import logging
from typing import Dict, Any

# Importar las herramientas
try:
    from mcp_tools import call_tool
except ImportError:
    logging.critical("Error: No se pudo importar 'mcp_tools.py'. Asegurate de que el archivo exista.")
    sys.exit(1)

# ════════════════════════════════════════════════════════════════════
# CONFIGURACIÓN DE LOGGING
# ════════════════════════════════════════════════════════════════════
# IMPORTANTE: stdout se reserva EXCLUSIVAMENTE para JSON-RPC
# Todos los logs van a stderr

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [SERVER] %(levelname)s: %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════════
# FUNCIONES DE RESPUESTA JSON-RPC 2.0
# ════════════════════════════════════════════════════════════════════

def create_jsonrpc_response(request_id: Any, result: str) -> Dict[str, Any]:
    """
    Crea una respuesta JSON-RPC 2.0 exitosa.
    
    Args:
        request_id: ID de la solicitud original
        result: Resultado de la herramienta como string
        
    Returns:
        Dict con estructura JSON-RPC 2.0
    """
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "result": [
            {
                "type": "text",
                "text": str(result)
            }
        ]
    }


def create_jsonrpc_error(request_id: Any, code: int, message: str) -> Dict[str, Any]:
    """
    Crea una respuesta JSON-RPC 2.0 de error.
    
    Args:
        request_id: ID de la solicitud original
        code: Código de error JSON-RPC
        message: Mensaje de error
        
    Returns:
        Dict con estructura JSON-RPC 2.0 de error
    """
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {
            "code": code,
            "message": message
        }
    }


# ════════════════════════════════════════════════════════════════════
# PROCESAMIENTO DE SOLICITUDES
# ════════════════════════════════════════════════════════════════════

def process_request(request: Dict[str, Any]) -> Dict[str, Any]:
    """
    Procesa una solicitud JSON-RPC 2.0.
    
    Args:
        request: Dict con la solicitud JSON-RPC
        
    Returns:
        Dict con la respuesta JSON-RPC
    """
    request_id = request.get("id")
    
    # ────────────────────────────────────────────────────────────────
    # VALIDACIÓN 1: Estructura JSON-RPC básica
    # ────────────────────────────────────────────────────────────────
    if request.get("jsonrpc") != "2.0":
        return create_jsonrpc_error(request_id, -32600, "Invalid Request: missing or invalid 'jsonrpc' field")
    
    if "method" not in request:
        return create_jsonrpc_error(request_id, -32600, "Invalid Request: missing 'method' field")
    
    if "params" not in request:
        return create_jsonrpc_error(request_id, -32600, "Invalid Request: missing 'params' field")
    
    method = request["method"]
    params = request["params"]
    
    # ────────────────────────────────────────────────────────────────
    # VALIDACIÓN 2: Método soportado (solo 'tools/call')
    # ────────────────────────────────────────────────────────────────
    if method != "tools/call":
        return create_jsonrpc_error(
            request_id,
            -32601,
            f"Method not found: '{method}'. Solo se soporta 'tools/call'"
        )
    
    # ────────────────────────────────────────────────────────────────
    # VALIDACIÓN 3: Parámetros de 'tools/call'
    # ────────────────────────────────────────────────────────────────
    tool_name = params.get("name")
    arguments = params.get("arguments")
    
    if not tool_name:
        return create_jsonrpc_error(
            request_id,
            -32602,
            "Invalid params: 'name' es requerido en params"
        )
    
    if arguments is None:
        return create_jsonrpc_error(
            request_id,
            -32602,
            "Invalid params: 'arguments' es requerido en params"
        )
    
    # ────────────────────────────────────────────────────────────────
    # EJECUCIÓN: Llamar a la herramienta
    # ────────────────────────────────────────────────────────────────
    try:
        result_text = call_tool(tool_name, arguments)
        return create_jsonrpc_response(request_id, result_text)
        
    except ValueError as e:
        # Tool no encontrada
        logger.warning(f"Intento de llamada a herramienta inexistente: {tool_name}")
        return create_jsonrpc_error(request_id, -32601, str(e))
        
    except Exception as e:
        # Error interno en la herramienta
        logger.error(f"Error inesperado ejecutando herramienta '{tool_name}': {e}", exc_info=True)
        return create_jsonrpc_error(
            request_id,
            -32000,
            f"Error interno del servidor al ejecutar '{tool_name}': {e}"
        )


# ════════════════════════════════════════════════════════════════════
# BUCLE PRINCIPAL (STDIO)
# ════════════════════════════════════════════════════════════════════

def main_loop():
    """
    Bucle principal del servidor MCP.
    
    Lee lineas JSON de stdin, procesa solicitudes y escribe respuestas a stdout.
    Los logs van a stderr para no contaminar el canal de comunicación.
    """
    logger.info("=" * 60)
    logger.info("MCP Training Server iniciado")
    logger.info("Protocolo: JSON-RPC 2.0 por stdio")
    logger.info("Herramientas disponibles: registrar_ejercicio, consultar_historial, calcular_1rm, estadisticas_usuario")
    logger.info("=" * 60)
    logger.info("Escuchando en stdin...")
    sys.stderr.flush()

    try:
        for line in sys.stdin:
            line = line.strip()
            
            # Ignorar lineas vacias
            if not line:
                continue
            
            logger.debug(f"Recibido: {line[:100]}...")  # Log truncado
            
            request = None
            response = None
            request_id = None
            
            try:
                # ────────────────────────────────────────────────────
                # PASO 1: Parsear JSON de entrada
                # ────────────────────────────────────────────────────
                request = json.loads(line)
                request_id = request.get("id")
                
                # ────────────────────────────────────────────────────
                # PASO 2: Procesar solicitud
                # ────────────────────────────────────────────────────
                response = process_request(request)
                
            except json.JSONDecodeError as e:
                # Error de parsing JSON
                logger.error(f"JSON malformado recibido: {line[:50]}... Error: {e}")
                response = create_jsonrpc_error(None, -32700, f"Parse error: {e}")
                
            except Exception as e:
                # Error inesperado durante el procesamiento
                logger.error(f"Error fatal procesando request: {e}", exc_info=True)
                response = create_jsonrpc_error(request_id, -32000, f"Error interno fatal: {e}")
            
            finally:
                # ────────────────────────────────────────────────────
                # PASO 3: Enviar respuesta a stdout
                # ────────────────────────────────────────────────────
                if response:
                    response_json = json.dumps(response, ensure_ascii=False)
                    logger.debug(f"Enviando: {response_json[:100]}...")
                    
                    # CRiTICO: flush=True asegura envio inmediato
                    print(response_json, flush=True)

    except KeyboardInterrupt:
        logger.info("Servidor detenido por usuario (KeyboardInterrupt)")
        
    except EOFError:
        logger.info("Canal stdin cerrado. Deteniendo servidor...")
        
    except Exception as e:
        logger.error(f"Error fatal en el bucle principal: {e}", exc_info=True)
        
    finally:
        logger.info("MCP Training Server detenido.")


# ════════════════════════════════════════════════════════════════════
# PUNTO DE ENTRADA
# ════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    main_loop()