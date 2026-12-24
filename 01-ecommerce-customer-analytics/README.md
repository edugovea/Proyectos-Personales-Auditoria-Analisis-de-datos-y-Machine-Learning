# Ecommerce Customer Analytics: Segmentación RFM y Clustering con K-Means

✅ **Estado:** completado.

Este proyecto implementa un sistema de análisis de comportamiento de clientes para una plataforma de comercio electrónico internacional. El objetivo es transformar datos transaccionales masivos en segmentos estratégicos mediante reglas lógicas de negocio y la validación de un algoritmo de aprendizaje no supervisado.

![Segmentación K-Means](reports/clusters_kmeans.png)

*Los 41 clientes con monto neto cero o negativo están en los grupos, pero no se ven en el gráfico: la escala logarítmica no los admite.*

## Resultados

### 1. Concentración de Facturación (Análisis por Reglas)
El análisis inicial reflejó una fuerte asimetría en la cartera: el segmento de clientes clasificado manualmente como **"Campeones"** representa únicamente el **21,4%** de la base de usuarios, pero concentra el **69% de la facturación neta** (£11,3M).

### 2. Comportamiento de Retención y Estacionalidad
Las cohortes de 2010 y 2011 retienen en promedio un **21%** de sus clientes al primer mes (entre 9% y 32% según la cohorte). La de diciembre de 2009 retiene un 35%, pero **no es comparable**: el dataset empieza ese mes, así que reúne a todos los que compraron entonces, incluidos clientes que ya venían comprando antes. Su retención mide a una cartera con clientes anteriores, no a clientes nuevos.

Esa misma cohorte muestra un patrón estacional: noviembre es su mes más alto en los dos años (**49,5%** en 2010 y 40,7% en 2011). Es compatible con las compras previas a Navidad, aunque la causa no se midió.

![Matriz de retención por cohortes](reports/heatmap_cohortes.png)

*Los datos terminan el 9 de diciembre de 2011: el último valor de cada fila es de un mes incompleto y no se compara con los demás.*

### 3. Contraste de Modelos: Reglas de Negocio vs. K-Means
Para elegir el número de clusters ($K$), se evaluó la inercia del modelo mediante el método del codo. La curva desciende de forma gradual y no muestra un quiebre marcado, por lo que se eligió $K=4$ por interpretabilidad de negocio: cuatro grupos que se pueden describir y accionar.

![Método del codo](reports/metodo_del_codo.png)

El algoritmo K-Means ($K=4$) coincidió con los extremos de la segmentación manual (puso al 92% de los "Perdidos" en el grupo "Inactivos") pero aportó mayor profundidad analítica en las zonas grises:
* **Segmentación de Leales:** Las reglas agrupan a 1.348 clientes como "Leales". El algoritmo dividió ese grupo: 570 seguían activos (grupo "Recientes", unos 25 días sin comprar), mientras que **619 clientes que suman £1,14M netos llevaban en promedio unos 3,6 meses sin comprar** (grupo "Se enfrían"), lo que los vuelve candidatos a acciones de reactivación. Los otros 159 quedaron en los dos grupos restantes. El grupo "Se enfrían" completo reúne 1.525 clientes de varios segmentos, con £2,6M netos y unos 7,6 meses sin comprar en promedio.
* **Qué aporta y qué no:** el enfriamiento **ya se veía en las reglas**. De esos 619 clientes, 586 (95%) tenían un puntaje de recencia de 3 sobre 5; la etiqueta "Leales" los ocultaba porque junta los puntajes 3, 4 y 5. Separar a los 774 de puntaje 3 encuentra a esos 586, aunque deja afuera a 33 y suma a 188 que siguen activos. Lo que suma el K-Means es dividirlos por su valor: los 586 que se enfrían tienen una mediana de 5 compras y £1.525 netos, contra 11 compras y £3.901 de los otros 188.

## Cómo funciona

### Datos

Se trabajó con el dataset público **Online Retail II** del Repositorio de Machine Learning de la UCI. Este registro contiene todas las transacciones de una empresa de retail registrada en el Reino Unido entre diciembre de 2009 y diciembre de 2011.
* **Volumen inicial:** 1.067.371 filas.
* **Alcance:** 2 años de historial transaccional, 41 valores en el campo país (no todos son países: figuran `Unspecified` y `European Community`) y £16,4M de facturación neta (£17,4M brutos menos £1,0M en anulaciones).

### Etapas

El proyecto se dividió en fases lógicas para asegurar la reproducibilidad del análisis:
1. **Manipulación de Datos (Pandas):** Carga, decodificación de caracteres (`latin-1`) y ejecución del pipeline de limpieza.
2. **Persistencia (SQLite):** Traspaso de los datos limpios a una base de datos relacional local (`retail.db`) para independizar el cómputo del archivo plano.
3. **Métricas RFM (SQL):** Uso de Expresiones de Tabla Común (CTEs) y funciones de agregación (`COUNT(DISTINCT)`, `MAX`, `SUM`) para calcular la Recencia, Frecuencia y el Monto, consolidando la información en una matriz de 5.878 clientes únicos. Los puntajes de 1 a 5 se asignan con `RANK()`: dos clientes con la misma cantidad de compras reciben siempre el mismo puntaje. Con `NTILE(5)`, la versión anterior, los 944 clientes con exactamente 2 compras se repartían entre dos puntajes según el orden de las filas.
4. **Análisis de Cohortes (Python/SQL):** Agrupación cronológica de clientes por su mes de debut para evaluar el comportamiento de retención en el tiempo.
5. **Agrupación Avanzada (K-Means):** Estabilización de la varianza mediante transformación logarítmica (`log1p`) y estandarización de escalas (`StandardScaler`) antes de evaluar el número óptimo de clusters y entrenar el modelo.

## Controles de calidad

Como paso previo al análisis, se desarrolló un pipeline de limpieza en Python para auditar la integridad de la base y mitigar anomalías que pudieran sesgar los resultados:

| Anomalía Detectada | Impacto Numérico | Tratamiento Aplicado | Justificación Técnica |
| :--- | :---: | :--- | :--- |
| **Registros Duplicados** | 34.335 filas | Eliminación con `.drop_duplicates()` | Líneas idénticas. Unas 22 mil salen del tramo del 1 al 9/12/2010, que está cargado dos veces. De las otras 12 mil no se conoce la causa: si fueran ventas reales, faltarían unas £55 mil netas (0,3%). |
| **Clientes Anónimos** | 243.007 filas | Exclusión con `.dropna(subset=['Customer ID'])` | Registros sin ID que impiden trazar el historial del usuario. |
| **Líneas de facturas canceladas** | 19.494 filas (8.292 facturas) | Exclusión mediante negación lógica (`~`) | Devoluciones identificadas con la letra 'C'. No cuentan como compras, pero su importe se resta del monto de cada cliente: los montos del análisis son netos. |
| **Cantidades Inválidas**| 22.950 filas | Filtrado de valores menores o iguales a cero | No representan una venta. Los datos no dicen la causa: pueden ser anulaciones, ajustes de stock o errores de carga. |
| **Precios Inválidos** | 6.207 filas | Filtrado de valores menores o iguales a cero | Sin precio no suman facturación. Los datos no dicen la causa. |

* **Resultado del proceso:** El dataset se depuró a un volumen de **779.425 líneas de factura válidas**, excluyendo de forma justificada el 27% del total original.

> *Nota: los conteos por anomalía no son aditivos. Una misma fila puede caer en
> varias categorías (p. ej., una factura cancelada con cantidad negativa) y los
> filtros se aplican de forma secuencial, por lo que la suma supera al neto
> efectivamente excluido (287.946 filas, 27%).*

**Por qué montos netos:** el cliente 16446 figuraba como "Leal" con £168.472 en compras, la octava cifra más alta de la base, pero había anulado casi todo: una sola compra de £168.469,60, doce minutos después de hacerla. Con montos netos queda en −£6. Son 41 los clientes con monto neto cero o negativo.

## Límites

* Las anulaciones se restan por cliente, porque el dataset no indica a qué factura corresponde cada una. Por eso la frecuencia todavía cuenta como compra una factura que después se anuló.
* Los montos incluyen cargos que no son productos, como envíos (`POST`), ajustes manuales (`M`) y pruebas (`TEST001`): 2.848 líneas por £306.236, el 1,8% de la facturación bruta. En las anulaciones pesan más: £315.216 de £1.023.763 (31%), en su mayoría ajustes manuales (`M`). No se excluyeron en ninguno de los dos casos.

## Cómo reproducirlo

1. Clonar el repositorio de forma local:
   ```bash
   git clone https://github.com/edugovea/Proyectos-Personales-Auditoria-Analisis-de-datos-y-Machine-Learning.git
   ```

2. Ingresar a la carpeta del proyecto:
   ```bash
   cd Proyectos-Personales-Auditoria-Analisis-de-datos-y-Machine-Learning/01-ecommerce-customer-analytics
   ```

3. Crear y activar un entorno virtual:
   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # Linux / Mac
   source .venv/bin/activate
   ```

4. Instalar las dependencias:
   ```bash
   pip install -r requirements.txt
   ```

5. Abrir y ejecutar el notebook de análisis:
   ```bash
   jupyter notebook notebooks/01_exploracion_limpieza.ipynb
   ```

> El dataset **Online Retail II** no se versiona en el repositorio por su tamaño. Descargarlo del [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/502/online+retail+ii), exportarlo a CSV y guardarlo como:
>
> ```
> 01-ecommerce-customer-analytics/data/online_retail_II.csv
> ```
>
> El notebook lo lee desde `data/` con encoding `latin-1`.

## Herramientas y estructura

* **Lenguaje:** Python 3.14
* **Librerías Principales:** Pandas, NumPy, Scikit-Learn
* **Entorno de Base de Datos:** SQLite3
* **Visualización:** Matplotlib, Seaborn

```text
01-ecommerce-customer-analytics/
├── notebooks/
│   └── 01_exploracion_limpieza.ipynb   # análisis completo
├── reports/                            # gráficos que genera el notebook
├── README.md
└── requirements.txt
```

## Evolución prevista: versión 2.0

La versión actual describe: agrupa a los clientes y muestra quiénes ya se están enfriando. La 2.0 va a buscar **predecir qué clientes van a dejar de comprar**, con los mismos datos y la misma limpieza.

Todavía no hay código ni resultados de esa etapa.
