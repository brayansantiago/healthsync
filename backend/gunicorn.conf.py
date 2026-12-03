bind = "0.0.0.0:8000"
workers = 2
threads = 2
timeout = 30
accesslog = "-"
errorlog = "-"
loglevel = "info"
control_socket_disable = True
# La app se crea una sola vez en el proceso maestro: si SECRET_KEY se genera
# aleatoriamente, los workers comparten la misma clave y las sesiones no se invalidan.
preload_app = True
