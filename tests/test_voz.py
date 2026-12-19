"""T03: fin de frase con audio sintético, el oído con micrófono y transcriptor de mentira.

Ningún test abre el micrófono ni baja modelos.
"""

import io
import tarfile
import threading
from pathlib import Path

import numpy as np
import pytest

from gauchada import voz
from gauchada.voz import (
    TASA,
    EstadoVoz,
    Evento,
    FinDeFrase,
    Oido,
    SinMicrofono,
    SinModelo,
    TranscriptorDeMentira,
)


def silencio(segundos, nivel=0.0005, semilla=0):
    return np.random.default_rng(semilla).normal(0, nivel, int(segundos * TASA)).astype(np.float32)


def voz_sintetica(segundos, nivel=0.1):
    t = np.arange(int(segundos * TASA)) / TASA
    # una "vocal" que sube y baja, como sílabas
    envolvente = 0.6 + 0.4 * np.sin(2 * np.pi * 4 * t)
    return (nivel * envolvente * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def pasar(detector, audio, pedazo=1600):
    """Le pasa el audio de a pedazos; devuelve (frase, segundos hasta que terminó)."""
    for i in range(0, len(audio), pedazo):
        frase = detector.agregar(audio[i : i + pedazo])
        if frase is not None:
            return frase, (i + pedazo) / TASA
    return None, None


# --- fin de frase ---


def test_termina_la_frase_tras_la_pausa():
    audio = np.concatenate([silencio(0.5), voz_sintetica(2.0), silencio(3.0)])
    frase, cuando = pasar(FinDeFrase(silencio_fin=1.2), audio)
    assert frase is not None
    # termina unos 1,2 s después de que se calla (la voz se apaga de a poco)
    assert 2.5 + 1.0 <= cuando <= 2.5 + 1.2 + 0.2
    # la frase trae la voz entera y un poco de antes
    assert 2.0 <= len(frase) / TASA <= 2.0 + 1.2 + 0.5


def test_no_corta_en_una_pausa_corta_entre_palabras():
    audio = np.concatenate(
        [silencio(0.3), voz_sintetica(1.0), silencio(0.6), voz_sintetica(1.0), silencio(2.0)]
    )
    frase, _ = pasar(FinDeFrase(silencio_fin=1.2), audio)
    assert frase is not None
    assert len(frase) / TASA >= 2.6  # las dos partes juntas


def test_silencio_solo_no_es_frase():
    frase, _ = pasar(FinDeFrase(), silencio(5.0))
    assert frase is None


def test_un_golpe_corto_no_es_frase():
    audio = np.concatenate([silencio(0.5), voz_sintetica(0.2, nivel=0.3), silencio(3.0)])
    detector = FinDeFrase()
    frase, _ = pasar(detector, audio)
    assert frase is None
    assert not detector.en_frase


def test_ruido_parejo_de_fondo_se_aprende_y_la_voz_igual_se_detecta():
    # Ruido de fondo parejo y fuerte (por ejemplo un ventilador) y una persona hablando más fuerte.
    ruido = lambda s, semilla: silencio(s, nivel=0.02, semilla=semilla)  # noqa: E731
    audio = np.concatenate([ruido(12.0, 1), voz_sintetica(2.0, nivel=0.3) + ruido(2.0, 2), ruido(3.0, 3)])
    frase, cuando = pasar(FinDeFrase(), audio)
    assert frase is not None
    assert 14.0 + 1.0 <= cuando <= 14.0 + 1.6


def test_una_frase_eterna_se_corta():
    audio = np.concatenate([silencio(0.5), voz_sintetica(20.0)])
    frase, cuando = pasar(FinDeFrase(largo_maximo=5.0), audio)
    assert frase is not None
    assert cuando <= 0.5 + 5.5


def test_si_ya_esta_hablando_al_abrir_se_recupera_en_la_primera_pausa():
    audio = np.concatenate([voz_sintetica(1.0), silencio(0.4), voz_sintetica(1.5), silencio(2.0)])
    frase, cuando = pasar(FinDeFrase(), audio)
    assert frase is not None
    assert cuando <= 2.9 + 1.4


def test_avisa_cuando_hay_voz():
    detector = FinDeFrase()
    detector.agregar(silencio(0.5))
    assert not detector.hay_voz
    detector.agregar(voz_sintetica(0.3))
    assert detector.hay_voz


def test_acepta_pedazos_de_cualquier_largo():
    audio = np.concatenate([silencio(0.5), voz_sintetica(1.5), silencio(2.0)])
    frase, _ = pasar(FinDeFrase(), audio, pedazo=137)
    assert frase is not None


# --- modelo ---


def test_sin_modelo_bajado(localappdata_de_prueba):
    assert voz.carpeta_modelo().is_relative_to(localappdata_de_prueba)
    assert not voz.modelo_bajado()
    with pytest.raises(SinModelo):
        voz.TranscriptorParakeet()


def _archivo_de_modelo_falso(tmp_path):
    contenido = io.BytesIO()
    with tarfile.open(fileobj=contenido, mode="w:bz2") as tar:
        for nombre in voz.ARCHIVOS_MODELO + ("README.md",):
            datos = f"falso {nombre}".encode()
            info = tarfile.TarInfo(f"sherpa-onnx-algo/{nombre}")
            info.size = len(datos)
            tar.addfile(info, io.BytesIO(datos))
    archivo = tmp_path / "modelo.tar.bz2"
    archivo.write_bytes(contenido.getvalue())
    return archivo


def test_bajar_modelo_comprueba_y_abre(tmp_path, localappdata_de_prueba):
    import hashlib

    archivo = _archivo_de_modelo_falso(tmp_path)
    suma = hashlib.sha256(archivo.read_bytes()).hexdigest()
    destino = voz.bajar_modelo(url=archivo.as_uri(), sha256=suma)
    assert destino == voz.carpeta_modelo()
    assert voz.modelo_bajado()
    assert not (destino / "README.md").exists()
    assert list(destino.parent.iterdir()) == [destino]  # no quedan restos


def test_bajar_modelo_rechaza_un_archivo_distinto(tmp_path, localappdata_de_prueba):
    archivo = _archivo_de_modelo_falso(tmp_path)
    with pytest.raises(ValueError):
        voz.bajar_modelo(url=archivo.as_uri(), sha256="0" * 64)
    assert not voz.modelo_bajado()
    assert list(voz.carpeta_modelos().iterdir()) == []


# --- el oído ---


class MicrofonoDeMentira:
    def __init__(self, entregar):
        self.entregar = entregar
        self.cerrado = False

    def cerrar(self):
        self.cerrado = True


class Avisos:
    def __init__(self):
        self.lista = []
        self.llego = threading.Event()

    def __call__(self, evento, texto):
        self.lista.append((evento, texto))
        if evento is not Evento.HABLANDO:
            self.llego.set()

    def finales(self):
        return [a for a in self.lista if a[0] is not Evento.HABLANDO]


def oido_de_prueba(*textos, microfono=None):
    avisos = Avisos()
    microfonos = []

    def abrir(entregar):
        if microfono is not None:
            raise microfono
        m = MicrofonoDeMentira(entregar)
        microfonos.append(m)
        return m

    transcriptor = TranscriptorDeMentira(*textos)
    oido = Oido(avisos, cargar_transcriptor=lambda: transcriptor, abrir_microfono=abrir)
    oido.cargar(en_hilo=False)
    return oido, avisos, microfonos, transcriptor


def hablar(microfono, audio, pedazo=1600):
    for i in range(0, len(audio), pedazo):
        microfono.entregar(audio[i : i + pedazo])


def test_oido_entiende_una_frase_y_cierra_el_microfono():
    oido, avisos, microfonos, transcriptor = oido_de_prueba("abrime WhatsApp")
    assert oido.estado is EstadoVoz.LISTA
    assert oido.abrir()
    assert oido.abierto
    hablar(microfonos[0], np.concatenate([silencio(0.3), voz_sintetica(1.5), silencio(1.5)]))
    assert avisos.llego.wait(5)
    assert avisos.finales() == [(Evento.ENTENDI, "abrime WhatsApp")]
    assert (Evento.HABLANDO, "") in avisos.lista  # hablar cuenta como uso
    assert microfonos[0].cerrado
    assert not oido.abierto
    assert len(transcriptor.recibidos) == 1


def test_oido_no_entendio():
    oido, avisos, microfonos, _ = oido_de_prueba("  ...  ")
    oido.abrir()
    hablar(microfonos[0], np.concatenate([silencio(0.3), voz_sintetica(1.0), silencio(1.5)]))
    assert avisos.llego.wait(5)
    assert avisos.finales() == [(Evento.NO_ENTENDI, "")]


def test_oido_cerrado_a_tiempo_no_avisa_nada():
    oido, avisos, microfonos, transcriptor = oido_de_prueba("algo")
    oido.abrir()
    hablar(microfonos[0], np.concatenate([silencio(0.3), voz_sintetica(1.0)]))
    oido.cerrar()
    assert microfonos[0].cerrado
    hablar(microfonos[0], silencio(2.0))  # audio que llega tarde
    assert not avisos.llego.wait(0.5)
    assert transcriptor.recibidos == []


def test_oido_sin_microfono():
    oido, avisos, _, _ = oido_de_prueba(microfono=SinMicrofono("no hay"))
    assert not oido.abrir()
    assert avisos.finales() == [(Evento.SIN_MICROFONO, "")]
    assert not oido.abierto


def test_oido_sin_modelo_no_abre_el_microfono():
    abiertos = []

    def sin_modelo():
        raise SinModelo("no está")

    oido = Oido(lambda *_: None, cargar_transcriptor=sin_modelo, abrir_microfono=abiertos.append)
    llamado = threading.Event()
    oido.cargar(al_terminar=llamado.set)
    assert llamado.wait(5)
    assert oido.estado is EstadoVoz.SIN_MODELO
    assert not oido.abrir()
    assert abiertos == []


def test_oido_modelo_roto():
    def roto():
        raise RuntimeError("archivo dañado")

    oido = Oido(lambda *_: None, cargar_transcriptor=roto, abrir_microfono=lambda e: None)
    oido.cargar(en_hilo=False)
    assert oido.estado is EstadoVoz.FALLA
    assert not oido.abrir()


def test_oido_se_puede_volver_a_abrir():
    oido, avisos, microfonos, _ = oido_de_prueba("uno", "dos")
    for esperado in ("uno", "dos"):
        avisos.llego.clear()
        oido.abrir()
        hablar(microfonos[-1], np.concatenate([silencio(0.3), voz_sintetica(1.0), silencio(1.5)]))
        assert avisos.llego.wait(5)
        assert avisos.finales()[-1] == (Evento.ENTENDI, esperado)
    assert len(microfonos) == 2
    assert all(m.cerrado for m in microfonos)


def test_una_frase_larga_aguanta_una_pausa_para_pensar():
    """Quien dicta un mensaje largo para a pensar: no se lo corta a la mitad."""
    audio = np.concatenate([silencio(0.5), voz_sintetica(3.0), silencio(1.5), voz_sintetica(1.5), silencio(3.0)])
    frase, cuando = pasar(FinDeFrase(), audio)
    assert frase is not None
    assert len(frase) / TASA > 5.5  # entró la segunda parte
    assert cuando > 6.5 + 1.8


def test_una_orden_corta_termina_rapido():
    audio = np.concatenate([silencio(0.5), voz_sintetica(1.2), silencio(3.0)])
    frase, cuando = pasar(FinDeFrase(), audio)
    assert frase is not None and cuando < 0.5 + 1.2 + 1.4


def test_espera_de_continuacion():
    from gauchada.voz import espera_de_continuacion

    assert espera_de_continuacion("Necesito que me abras WhatsApp.") == 0
    assert espera_de_continuacion("¿No vas a escribir?") == 0
    assert espera_de_continuacion("Quiero que") >= 2.5
    assert espera_de_continuacion("Quiero que te metas y escribas eh.") >= 2.5
    assert 0 < espera_de_continuacion("Su mensaje") < 2.5
    assert espera_de_continuacion("") == 0


def test_junta_la_oracion_que_quedo_a_medias():
    """ "Quiero que" (pausa) "le escribas a Juan." llega como un solo pedido."""
    avisos = []
    listo = threading.Event()

    def avisar(evento, texto):
        avisos.append((evento, texto))
        if evento in (Evento.ENTENDI, Evento.NO_ENTENDI):
            listo.set()

    entregar = []

    class Mic:
        def cerrar(self):
            pass

    def abrir_mic(entrega):
        entregar.append(entrega)
        return Mic()

    oido = Oido(avisar, cargar_transcriptor=lambda: TranscriptorDeMentira("Quiero que", "le escribas a Juan."), abrir_microfono=abrir_mic)
    oido.cargar(en_hilo=False)
    assert oido.abrir()
    audio = np.concatenate([silencio(0.5), voz_sintetica(1.0), silencio(1.6), voz_sintetica(1.5), silencio(2.5)])
    for i in range(0, len(audio), 1600):
        entregar[0](audio[i : i + 1600])
    assert listo.wait(5)
    assert (Evento.ENTENDI, "Quiero que le escribas a Juan.") in avisos


def test_un_ruido_de_fondo_no_deja_el_microfono_abierto():
    """Después de "abrime el", ruidos que no son palabras no alargan la espera sin fin."""
    listo = threading.Event()
    avisos = []
    entregar = []
    cerrado = []

    class Mic:
        def cerrar(self):
            cerrado.append(True)

    def avisar(evento, texto):
        avisos.append((evento, texto))
        if evento in (Evento.ENTENDI, Evento.NO_ENTENDI):
            listo.set()

    oido = Oido(avisar, cargar_transcriptor=lambda: TranscriptorDeMentira("abrime el", "", "", "", "", ""), abrir_microfono=lambda e: entregar.append(e) or Mic())
    oido.cargar(en_hilo=False)
    assert oido.abrir()
    ruido = [silencio(1.6), voz_sintetica(0.6)] * 8
    audio = np.concatenate([silencio(0.5), voz_sintetica(1.0)] + ruido + [silencio(1.0)])
    for i in range(0, len(audio), 1600):
        entregar[0](audio[i : i + 1600])
    assert listo.wait(5)
    assert (Evento.ENTENDI, "abrime el") in avisos and cerrado
