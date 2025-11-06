#!/usr/bin/env python
"""
Script de prueba robusto para el servidor MCP Training.

Este script inicia una nueva instancia del servidor para CADA prueba,
envia una solicitud y luego captura tanto la respuesta (stdout)
como los logs o errores (stderr).

Usa 'colorama' para una salida legible.
¡Asegurate de instalarlo! -> pip install colorama pydantic
"""
import subprocess
import json
import sys
import traceback
import time
import locale
from typing import Tuple, Dict, Any

# --- Configuración de Colorama ---
try:
    from colorama import Fore, Style, init
    # Inicializa colorama para que funcione en Windows y autoresetee los colores
    init(autoreset=True)
except ImportError:
    print("Advertencia: 'colorama' no está instalado. Ejecuta 'pip install colorama' para salida con colores.")
    # Crear clase Ficticia para que el script no falle si colorama no está
    class DummyColor:
        def __getattr__(self, name):
            return "" # Retorna una cadena vacia para cualquier atributo
    Fore = DummyColor()
    Style = DummyColor()
# --- Fin de Configuración de Colorama ---


# Contador global para IDs de request unicos
SERVER_PROCESS_COUNT = 0

def send_request(tool_name: str, arguments: dict) -> Tuple[dict, str]:
    """
    Inicia el servidor, envia un unico request JSON-RPC y obtiene la respuesta.
    
    VERSIÓN ROBUSTA: Captura y muestra el stderr del servidor si la respuesta está vacia
    o si el servidor falla al iniciarse.
    """
    global SERVER_PROCESS_COUNT
    SERVER_PROCESS_COUNT += 1
    
    # Usar sys.executable asegura que usemos el mismo 'python' que está ejecutando el test
    # Esto es crucial para que encuentre las bibliotecas del entorno virtual
    python_exe = sys.executable
    server_command = [python_exe, 'server.py']
    
    process = None
    response_line = ""
    logs = ""

    try:
        # Obtener el encoding preferido del sistema (ej. 'cp1252' en Windows)
        # Esto es para decodificar correctamente la salida del server.py si usa print()
        system_encoding = locale.getpreferredencoding(False)

        process = subprocess.Popen(
            server_command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, # Capturar stderr es clave
            text=True,
            encoding=system_encoding, # Usar el encoding del sistema
            errors='replace', # Reemplazar caracteres problemáticos
            cwd='.', # Asegurarse de que corra en el directorio actual
            bufsize=1 # Line-buffered
        )

        request = {
            "jsonrpc": "2.0",
            "id": SERVER_PROCESS_COUNT,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments}
        }
        
        request_json = json.dumps(request) + '\n'
        
        # Escribir en stdin
        process.stdin.write(request_json)
        process.stdin.flush()
        process.stdin.close() # Cerrar stdin para señalar el fin del input

        # --- Lógica de Lectura Robusta ---
        # Leer stdout y stderr
        # Usar communicate() es más seguro para evitar bloqueos
        # Timeout de 5 segundos por si el servidor se cuelga
        try:
            stdout_data, stderr_data = process.communicate(timeout=5)
            response_line = stdout_data.splitlines()[0] if stdout_data else ""
            logs = stderr_data
        except subprocess.TimeoutExpired:
            process.kill()
            stdout_data, stderr_data = process.communicate()
            logs = stderr_data + "\nERROR: Proceso del servidor superó el timeout (5s) y fue terminado."
            raise json.JSONDecodeError("Timeout del servidor", "", 0)

        # ======================================================
        # INICIO DE LA CORRECCIÓN
        # ======================================================
        
        # Verificar si la respuesta está vacia ANTES de intentar parsearla
        if not response_line:
            print(Fore.RED + "\n---  ERROR: RESPUESTA VACÍA DEL SERVIDOR  ---")
            print(Fore.RED + "El servidor 'server.py' probablemente falló al iniciarse.")
            print(Fore.YELLOW + "Causa más probable: 'pydantic' no está instalado o hay un 'ImportError'.")
            print(Fore.YELLOW + "--- Salida de Error del Servidor (stderr) ---")
            if logs:
                # Imprimir logs linea por linea para mejor formato
                for log_line in logs.splitlines():
                    print(Fore.WHITE + f"  [SERVER_ERR] {log_line}")
            else:
                print(Fore.WHITE + "[No se capturó salida de error. Verifica que 'server.py' exista.]")
            print(Fore.YELLOW + "---------------------------------------------")
            
            # Forzar el error original, pero ahora el usuario ya vio el log
            raise json.JSONDecodeError("Respuesta vacia del servidor. Revisa el log de stderr arriba.", response_line, 0)
            
        # Si la respuesta no está vacia, proceder normalmente
        response = json.loads(response_line)
        
        # ======================================================
        # FIN DE LA CORRECCIÓN
        # ======================================================

        return response, logs

    except Exception as e:
        # Imprimir el traceback del error del script de prueba
        print(Fore.RED + f"\n[Error en el cliente de prueba (test_server.py)]: {e}")
        # Re-lanzar la excepción para detener las pruebas
        raise
    finally:
        # Asegurarse de que el proceso del servidor siempre muera
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2) # Esperar a que el proceso muera
            except subprocess.TimeoutExpired:
                process.kill()

def print_test_header(title: str):
    """Imprime un cabezal bonito para cada prueba."""
    print(Style.BRIGHT + "\n" + "="*60)
    print(f"TEST: {title}")
    print("="*60 + Style.RESET_ALL)

def print_request(tool_name: str, arguments: dict):
    """Imprime el request formateado."""
    print(Fore.CYAN + "\n REQUEST:")
    print(Fore.CYAN + f"  Herramienta: {tool_name}")
    for key, value in arguments.items():
        print(Fore.CYAN + f"  Argumento '{key}': {value}")

def print_response(response: dict, logs: str):
    """Imprime la respuesta y los logs formateados."""
    print(Fore.WHITE + "\n RESPONSE (stdout):")
    if "result" in response:
        result_text = response['result'][0]['text']
        if " Error de validación" in result_text:
             # El servidor manejó un error de validación (Pydantic)
             print(Fore.YELLOW + "  " + result_text.replace('\n', '\n  '))
        else:
             # Éxito real
             print(Fore.GREEN + "  " + result_text.replace('\n', '\n  '))
    elif "error" in response:
        # Error a nivel JSON-RPC (ej. tool no encontrada)
        print(Fore.RED + f"  Error Code: {response['error']['code']}")
        print(Fore.RED + f"  Error Message: {response['error']['message']}")
    else:
        print(Fore.RED + f"  Respuesta JSON inválida: {response}")

    print(Style.DIM + "\n LOGS (stderr):")
    if logs.strip():
        for log_line in logs.strip().splitlines():
            print(Style.DIM + f"  [SERVER_LOG] {log_line}")
    else:
        print(Style.DIM + "  (vacio)")


def test_registrar_ejercicio():
    """Prueba: Registrar un ejercicio"""
    print_test_header("TEST 1: Registrar Ejercicio")
    args = {
        "user_id": "user_001",
        "ejercicio": "Sentadilla",
        "series": 5,
        "repeticiones": 5,
        "peso_kg": 100.0
    }
    print_request("registrar_ejercicio", args)
    response, logs = send_request("registrar_ejercicio", args)
    print_response(response, logs)
    assert "result" in response and " Registrado" in response["result"][0]["text"]

def test_consultar_historial():
    """Prueba: Consultar historial"""
    print_test_header("TEST 2: Consultar Historial")
    args = {"user_id": "user_001", "ultimos_n": 5}
    print_request("consultar_historial", args)
    response, logs = send_request("consultar_historial", args)
    print_response(response, logs)
    assert "result" in response and "ultimos" in response["result"][0]["text"]

def test_calcular_1rm():
    """Prueba: Calcular 1RM"""
    print_test_header("TEST 3: Calcular 1RM (Éxito)")
    args = {"peso": 100, "repeticiones": 8}
    print_request("calcular_1rm", args)
    response, logs = send_request("calcular_1rm", args)
    print_response(response, logs)
    assert "result" in response and "1RM Estimado" in response["result"][0]["text"]

def test_estadisticas_usuario():
    """Prueba: Estadisticas de usuario"""
    print_test_header("TEST 4: Estadisticas de Usuario")
    args = {"user_id": "user_001"}
    print_request("estadisticas_usuario", args)
    response, logs = send_request("estadisticas_usuario", args)
    print_response(response, logs)
    assert "result" in response and "Perfil de" in response["result"][0]["text"]

def test_error_tool_no_encontrada():
    """Prueba: Error cuando la herramienta no existe"""
    print_test_header("TEST 5: Error - Tool No Encontrada")
    args = {"user_id": "user_001"}
    print_request("herramienta_falsa", args)
    response, logs = send_request("herramienta_falsa", args)
    print_response(response, logs)
    assert "error" in response and "no encontrada" in response["error"]["message"]

def test_error_argumentos_invalidos():
    """Prueba: Error con argumentos inválidos (Pydantic debe atraparlo)"""
    print_test_header("TEST 6: Error - Argumentos Inválidos (via Pydantic)")
    args = {
        "user_id": "user_001",
        "ejercicio": "Sentadilla",
        "series": "cinco", #  Inválido (debe ser int)
        "repeticiones": 5,
        "peso_kg": 100.0
    }
    print_request("registrar_ejercicio", args)
    response, logs = send_request("registrar_ejercicio", args)
    print_response(response, logs)
    # Pydantic devuelve el error como un string en el 'result'
    assert "result" in response and " Error de validación" in response["result"][0]["text"]

def main():
    """Ejecuta todas las pruebas en orden."""
    print(Style.BRIGHT + "\n" + "🏋️ " * 20)
    print("MCP TRAINING SERVER - SUITE DE PRUEBAS ROBUSTA")
    print("🏋️ " * 20 + Style.RESET_ALL)
    
    # Asegurarse de que estamos en el directorio correcto
    script_dir = getattr(sys, '_MEIPASS', sys.path[0])
    if script_dir:
        try:
            # Cambiar al directorio del script para que 'server.py' se encuentre
            import os
            os.chdir(script_dir)
        except Exception:
            pass # Continuar de todas formas
            
    print(f"Directorio de trabajo: {os.getcwd()}")
    print(f"Usando Python: {sys.executable}")
    
    # Limpiar datos de pruebas anteriores si existen
    try:
        historial_path = "data/historial/user_001.json"
        if os.path.exists(historial_path):
            os.remove(historial_path)
            print(f"Limpiado archivo de historial antiguo: {historial_path}")
    except Exception as e:
        print(f"Advertencia: No se pudo limpiar el historial - {e}")

    tests_pasados = 0
    tests_totales = 6
    
    try:
        # Pruebas exitosas
        test_registrar_ejercicio()
        tests_pasados += 1
        
        test_consultar_historial()
        tests_pasados += 1
        
        test_calcular_1rm()
        tests_pasados += 1
        
        test_estadisticas_usuario()
        tests_pasados += 1
        
        # Pruebas de error
        test_error_tool_no_encontrada()
        tests_pasados += 1
        
        test_error_argumentos_invalidos()
        tests_pasados += 1
        
        print("\n" + "="*60)
        print(Fore.GREEN + Style.BRIGHT + f" {tests_pasados}/{tests_totales} PRUEBAS COMPLETADAS EXITOSAMENTE")
        print("="*60)
        print("\n💡 Tip: Revisa los logs [SERVER_LOG] en gris para más detalles\n")
        
    except Exception as e:
        print(Fore.RED + Style.BRIGHT + "\n" + "B" * 60)
        print(Fore.RED + Style.BRIGHT + f" ERROR FATAL EN LAS PRUEBAS: {e}")
        print(Fore.RED + Style.BRIGHT + "B" * 60)
        traceback.print_exc()
        print(Fore.YELLOW + f"\nCompletadas {tests_pasados}/{tests_totales} pruebas antes del error.")
        sys.exit(1) # Salir con código de error si las pruebas fallan


if __name__ == "__main__":
    main()