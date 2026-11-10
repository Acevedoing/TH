"""Plantillas preconfiguradas. Se copian al crear una encuesta y se pueden ajustar."""


def _likert(id_: str, texto: str, dimension: str) -> dict:
    return {"id": id_, "texto": texto, "tipo": "likert5", "dimension": dimension, "obligatoria": True}


ENPS = {
    "id": "enps",
    "texto": "¿Qué tan probable es que recomiendes esta empresa como un buen lugar para trabajar? (0 a 10)",
    "tipo": "enps",
    "dimension": "Compromiso",
    "obligatoria": True,
}
ABIERTA_MEJORA = {
    "id": "mejora",
    "texto": "¿Qué deberíamos mejorar?",
    "tipo": "abierta",
    "obligatoria": False,
}

MOTIVOS_RETIRO = [
    "Mejor oferta salarial",
    "Desarrollo profesional",
    "Relación con el jefe",
    "Clima laboral",
    "Carga de trabajo u horario",
    "Motivos personales o familiares",
    "Estudios",
    "Traslado de ciudad",
    "Otro",
]

PLANTILLAS: dict[str, dict] = {
    "clima": {
        "nombre": "Encuesta de clima organizacional",
        "anonima": True,
        "descripcion": "Escala 1 (totalmente en desacuerdo) a 5 (totalmente de acuerdo). Es anónima.",
        "preguntas": [
            _likert("lid1", "Mi jefe inmediato me da retroalimentación útil sobre mi trabajo", "Liderazgo"),
            _likert("lid2", "Mi jefe inmediato me trata con respeto", "Liderazgo"),
            _likert("com1", "Recibo a tiempo la información que necesito para hacer mi trabajo", "Comunicación"),
            _likert("rec1", "Siento que mi trabajo es reconocido", "Reconocimiento"),
            _likert("des1", "Tengo oportunidades de aprender y crecer en la empresa", "Desarrollo"),
            _likert("bie1", "Puedo equilibrar mi vida laboral y personal", "Bienestar"),
            _likert("seg1", "Me siento seguro física y psicológicamente en mi trabajo", "Bienestar"),
            _likert("equ1", "En mi equipo nos apoyamos para cumplir los objetivos", "Trabajo en equipo"),
            ENPS,
            ABIERTA_MEJORA,
        ],
    },
    "pulso": {
        "nombre": "Pulso de bienestar",
        "anonima": True,
        "descripcion": "Tres preguntas rápidas. Es anónima.",
        "preguntas": [
            _likert("p1", "Esta semana me sentí con energía para hacer mi trabajo", "Bienestar"),
            _likert("p2", "Mi carga de trabajo fue manejable", "Bienestar"),
            _likert("p3", "Me sentí parte del equipo", "Pertenencia"),
            {"id": "com", "texto": "¿Algo que quieras contarnos?", "tipo": "abierta", "obligatoria": False},
        ],
    },
    "enps": {"nombre": "eNPS trimestral", "anonima": True, "descripcion": "Es anónima.", "preguntas": [ENPS, ABIERTA_MEJORA]},
    "onboarding_30": {
        "nombre": "Onboarding — 30 días",
        "anonima": False,
        "descripcion": "Nos ayuda a mejorar el proceso de ingreso.",
        "preguntas": [
            _likert("o1", "La inducción me preparó para empezar mi trabajo", "Inducción"),
            _likert("o2", "Recibí a tiempo las herramientas y accesos que necesitaba", "Inducción"),
            _likert("o3", "Mi jefe inmediato me acompañó en mis primeras semanas", "Liderazgo"),
            {"id": "o4", "texto": "¿Qué te habría ayudado en tus primeros días?", "tipo": "abierta", "obligatoria": False},
        ],
    },
    "onboarding_90": {
        "nombre": "Onboarding — 90 días",
        "anonima": False,
        "descripcion": "Seguimiento a tus primeros tres meses.",
        "preguntas": [
            _likert("n1", "Tengo claro lo que se espera de mi cargo", "Rol"),
            _likert("n2", "El cargo corresponde a lo que me ofrecieron", "Rol"),
            _likert("n3", "Me veo trabajando aquí dentro de un año", "Permanencia"),
            {"id": "n4", "texto": "¿Qué cambiarías del proceso de ingreso?", "tipo": "abierta", "obligatoria": False},
        ],
    },
    "retiro": {
        "nombre": "Entrevista de retiro",
        "anonima": False,
        "descripcion": "Identificada: alimenta el análisis de rotación voluntaria.",
        "preguntas": [
            {"id": "motivo", "texto": "Motivo principal del retiro", "tipo": "seleccion_unica", "opciones": MOTIVOS_RETIRO, "obligatoria": True},
            {"id": "otros", "texto": "Otros motivos que influyeron", "tipo": "seleccion_multiple", "opciones": MOTIVOS_RETIRO, "obligatoria": False},
            _likert("r1", "Recomendaría la empresa a un amigo", "Compromiso"),
            _likert("r2", "Volvería a trabajar aquí", "Compromiso"),
            {"id": "r3", "texto": "¿Qué podría haber hecho la empresa para que te quedaras?", "tipo": "abierta", "obligatoria": False},
        ],
    },
    "satisfaccion_evento": {
        "nombre": "Satisfacción de actividad",
        "anonima": True,
        "descripcion": "Es anónima.",
        "preguntas": [
            _likert("s1", "La actividad cumplió mis expectativas", "Satisfacción"),
            _likert("s2", "La organización y logística fueron adecuadas", "Satisfacción"),
            {"id": "s3", "texto": "Sugerencias", "tipo": "abierta", "obligatoria": False},
        ],
    },
}  # fmt: skip
