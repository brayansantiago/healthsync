#include <curl/curl.h>

#include <algorithm>
#include <cctype>
#include <chrono>
#include <csignal>
#include <cstdlib>
#include <ctime>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <thread>

namespace {

volatile sig_atomic_t g_detener = 0;

void manejar_senal(int) {
    g_detener = 1;
}

std::string timestamp_utc() {
    std::time_t ahora = std::time(nullptr);
    std::tm utc{};
    gmtime_r(&ahora, &utc);
    char buf[32];
    std::strftime(buf, sizeof(buf), "%Y-%m-%dT%H:%M:%SZ", &utc);
    return std::string(buf);
}

void registrar_evento(const std::string& modo, const std::string& mensaje) {
    std::string linea = "[" + timestamp_utc() + "] [robot:" + modo + "] " + mensaje;
    std::cout << linea << std::endl;
    std::ofstream archivo("/var/log/worker/robot-" + modo + ".log", std::ios::app);
    if (archivo.is_open()) {
        archivo << linea << '\n';
    }
}

size_t acumular_respuesta(char* datos, size_t tam, size_t n, void* destino) {
    const size_t total = tam * n;
    auto* salida = static_cast<std::string*>(destino);
    if (salida->size() + total > 1024U * 1024U) {
        return 0;
    }
    salida->append(datos, total);
    return total;
}

bool es_id_numerico_valido(const std::string& texto) {
    if (texto.empty() || texto.size() > 20) {
        return false;
    }
    return std::all_of(texto.begin(), texto.end(), [](unsigned char c) {
        return std::isdigit(c) != 0;
    });
}

std::string peticion_http(
    const std::string& metodo,
    const std::string& url,
    const std::string& token,
    long* codigo_http
) {
    std::string cuerpo;
    *codigo_http = 0;

    CURL* curl = curl_easy_init();
    if (!curl) {
        return cuerpo;
    }

    std::string header_token = "X-Internal-Token: " + token;
    curl_slist* encabezados = nullptr;
    encabezados = curl_slist_append(encabezados, header_token.c_str());
    encabezados = curl_slist_append(encabezados, "Accept: application/json, text/plain");

    curl_easy_setopt(curl, CURLOPT_URL, url.c_str());
    curl_easy_setopt(curl, CURLOPT_HTTPHEADER, encabezados);
    curl_easy_setopt(curl, CURLOPT_CONNECTTIMEOUT, 5L);
    curl_easy_setopt(curl, CURLOPT_TIMEOUT, 10L);
    curl_easy_setopt(curl, CURLOPT_FOLLOWLOCATION, 0L);
    curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, acumular_respuesta);
    curl_easy_setopt(curl, CURLOPT_WRITEDATA, &cuerpo);

    if (metodo == "POST") {
        curl_easy_setopt(curl, CURLOPT_POST, 1L);
        curl_easy_setopt(curl, CURLOPT_POSTFIELDS, "");
        curl_easy_setopt(curl, CURLOPT_POSTFIELDSIZE, 0L);
    }

    if (curl_easy_perform(curl) == CURLE_OK) {
        curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, codigo_http);
    }

    curl_slist_free_all(encabezados);
    curl_easy_cleanup(curl);
    return cuerpo;
}

void ejecutar_validador(const std::string& backend, const std::string& token) {
    long codigo = 0;
    std::string respuesta = peticion_http(
        "GET",
        backend + "/api/internal/profesionales/pendientes-validables",
        token,
        &codigo
    );
    if (codigo != 200) {
        registrar_evento("validador", "Error consultando pendientes validables. HTTP " + std::to_string(codigo));
        return;
    }

    std::istringstream flujo(respuesta);
    std::string linea;
    int procesados = 0;
    int aprobados = 0;

    while (std::getline(flujo, linea)) {
        if (!linea.empty() && linea.back() == '\r') {
            linea.pop_back();
        }
        if (linea.empty()) {
            continue;
        }
        if (!es_id_numerico_valido(linea)) {
            registrar_evento("validador", "ID descartado por formato inválido.");
            continue;
        }
        procesados++;
        long cod_aprob = 0;
        std::string resp_aprob = peticion_http(
            "POST",
            backend + "/api/internal/profesionales/" + linea + "/aprobar",
            token,
            &cod_aprob
        );
        if (cod_aprob == 200 && resp_aprob.find("\"aprobado\":true") != std::string::npos) {
            aprobados++;
            registrar_evento("validador", "Profesional #" + linea + " validado y activado.");
        } else if (cod_aprob == 200 && resp_aprob.find("\"aprobado\": true") != std::string::npos) {
            aprobados++;
            registrar_evento("validador", "Profesional #" + linea + " validado y activado.");
        } else if (cod_aprob != 200) {
            registrar_evento("validador", "Fallo al aprobar profesional #" + linea + ". HTTP " + std::to_string(cod_aprob));
        }
    }

    registrar_evento(
        "validador",
        "Ciclo completado. Validables: " + std::to_string(procesados) + ", aprobados: " + std::to_string(aprobados)
    );
}

void ejecutar_monitor(const std::string& backend, const std::string& token, unsigned long ciclo) {
    long codigo = 0;
    std::string respuesta = peticion_http(
        "POST",
        backend + "/api/internal/alertas/evaluar",
        token,
        &codigo
    );
    if (codigo != 200) {
        registrar_evento("monitor", "Error evaluando alertas. HTTP " + std::to_string(codigo));
        return;
    }
    const bool hubo_disparos =
        respuesta.find("\"disparadas\":0") == std::string::npos &&
        respuesta.find("\"disparadas\": 0") == std::string::npos;

    if (hubo_disparos) {
        registrar_evento("monitor", "Alertas disparadas: " + respuesta);
    } else if (ciclo % 60UL == 1UL) {
        registrar_evento("monitor", "Latido activo (ciclo #" + std::to_string(ciclo) + "): sin nuevas alertas.");
    }
}

}

int main() {
    std::signal(SIGTERM, manejar_senal);
    std::signal(SIGINT, manejar_senal);

    const char* env_backend = std::getenv("BACKEND_URL");
    const char* env_token = std::getenv("WORKER_TOKEN");
    const char* env_modo = std::getenv("WORKER_MODE");
    const char* env_intervalo = std::getenv("WORKER_INTERVAL_SECONDS");

    std::string backend = env_backend ? env_backend : "http://backend:8000";
    while (!backend.empty() && backend.back() == '/') {
        backend.pop_back();
    }
    std::string token = env_token ? env_token : "";
    std::string modo = env_modo ? env_modo : "validador";
    if (modo != "validador" && modo != "monitor") {
        modo = "validador";
    }

    int intervalo = 60;
    if (env_intervalo) {
        try {
            intervalo = std::stoi(env_intervalo);
        } catch (...) {
            intervalo = (modo == "monitor") ? 1 : 60;
        }
    } else {
        intervalo = (modo == "monitor") ? 1 : 60;
    }
    if (intervalo < 1) {
        intervalo = 1;
    }

    curl_global_init(CURL_GLOBAL_DEFAULT);
    registrar_evento(modo, "Iniciado. Intervalo: " + std::to_string(intervalo) + " s");

    unsigned long ciclo = 0;
    while (!g_detener) {
        ciclo++;
        if (modo == "monitor") {
            ejecutar_monitor(backend, token, ciclo);
        } else {
            ejecutar_validador(backend, token);
        }

        const int pasos = intervalo * 5;
        for (int i = 0; i < pasos && !g_detener; i++) {
            std::this_thread::sleep_for(std::chrono::milliseconds(200));
        }
    }

    curl_global_cleanup();
    registrar_evento(modo, "Detenido correctamente.");
    return 0;
}
