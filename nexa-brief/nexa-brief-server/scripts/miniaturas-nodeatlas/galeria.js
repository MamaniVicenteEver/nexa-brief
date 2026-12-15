const elemento = id => document.getElementById(id)
const galeria = elemento('galeria')
const editor = elemento('editor')
const lienzo = elemento('lienzo')
const archivo = elemento('archivo')
const botones = document.querySelectorAll('#formatos button')
const categorias = document.querySelectorAll('#categorias button')
const busqueda = elemento('busqueda')
const familia = elemento('familia')
const plantillas = new Map()
const tarjetas = new Map()
const cambios = new Map()
let catalogo
let formato = ''
let categoria = ''
let ordenGaleria = []
let visibles = []
let actual
let revision = 0
let temporizador

function notificar(mensaje, destino = 'aviso') {
  const nodo = elemento(destino)
  nodo.textContent = mensaje
  nodo.hidden = !mensaje
}

function descargar(nombre, blob) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = nombre
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 30000)
}

function guardarJSON(nombre, valor) {
  descargar(nombre, new Blob([JSON.stringify(valor, null, 2)], {type:'application/json'}))
}

function plano(texto) {
  return texto.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'')
}

function filtrar() {
  const filtro = plano(busqueda.value.trim())
  for (const boton of categorias) {
    boton.setAttribute('aria-pressed', boton.dataset.categoria === categoria)
  }
  const candidatos = ordenGaleria.filter(ficha => {
    if (categoria && ficha.categoria !== categoria) return false
    const texto = [ficha.nombre, ficha.id, ficha.familia, ficha.categoria, ficha.descripcion, ficha.formato,
      ...(ficha.ejemplos || []),
      ...Object.values((cambios.get(ficha.id) || plantillas.get(ficha.id).datos).textos)].join(' ').replaceAll('*','')
    const coincide = familia.value === 'nuevas'
      ? ficha.coleccion === 'nuevas'
      : !familia.value || ficha.familia === familia.value
    return coincide && plano(texto).includes(filtro)
  })
  for (const boton of botones) {
    const tipo = boton.dataset.formato
    boton.setAttribute('aria-pressed', formato === tipo)
    boton.querySelector('span').textContent = candidatos.filter(f => !tipo || f.formato === tipo).length
  }
  visibles = candidatos.filter(f => !formato || f.formato === formato)
  for (const ficha of catalogo.plantillas) tarjetas.get(ficha.id).hidden = !visibles.includes(ficha)
  elemento('vacio').hidden = visibles.length !== 0
  elemento('horizontales').classList.toggle('destacadas', !categoria && !familia.value && !filtro)
  for (const grupo of galeria.children) {
    grupo.hidden = !visibles.some(f => f.formato === grupo.dataset.formato)
  }
}

function crearTarjeta(ficha) {
  const tarjeta = elemento('tarjeta').content.firstElementChild.cloneNode(true)
  tarjeta.dataset.id = ficha.id
  tarjeta.querySelector('.numero').textContent = ficha.id.replace('miniatura','').padStart(2, '0')
  if (catalogo.destacadas.includes(ficha.id)) tarjeta.querySelector('.categoria').textContent = ficha.categoria
  tarjeta.querySelector('.nombre').textContent = ficha.nombre
  tarjeta.title = ficha.descripcion
  tarjeta.addEventListener('click', () => abrir(ficha))
  tarjetas.set(ficha.id, tarjeta)
  const grupo = ficha.formato === '16:9' ? elemento('horizontales') : elemento('verticales')
  grupo.append(tarjeta)
}

function mostrarTarjeta(ficha, canvas) {
  const reducido = document.createElement('canvas')
  reducido.width = canvas.width / 2
  reducido.height = canvas.height / 2
  reducido.getContext('2d').drawImage(canvas,0,0,reducido.width,reducido.height)
  tarjetas.get(ficha.id).querySelector('.muestra').replaceChildren(reducido)
}

function actualizarVista() {
  const version = ++revision
  const ficha = actual
  const datos = cambios.get(ficha.id)
  elemento('png').disabled = elemento('datos').disabled = true
  clearTimeout(temporizador)
  temporizador = setTimeout(async () => {
    try {
      const canvas = await NodeAtlas.render(plantillas.get(ficha.id),datos)
      if (version !== revision) return
      lienzo.replaceChildren(canvas)
      notificar(canvas.dataset.avisoPareja || '', 'avisoPareja')
      mostrarTarjeta(ficha,canvas)
      notificar('','error')
      elemento('png').disabled = elemento('datos').disabled = false
    } catch (error) {
      if (version === revision) {
        notificar(error.message,'error')
        elemento('error').scrollIntoView({block:'nearest'})
      }
    }
  },60)
}

function cargarFoto(file) {
  return new Promise((resolve,reject) => {
    const lector = new FileReader()
    lector.onload = () => resolve(lector.result)
    lector.onerror = () => reject(Error('No se pudo leer el archivo'))
    lector.readAsDataURL(file)
  })
}

function construirGuia(guia) {
  const panel = elemento('guia')
  panel.replaceChildren()
  function linea(etiqueta, valor, contenedor = panel) {
    const p = document.createElement('p')
    const fuerte = document.createElement('strong')
    fuerte.textContent = etiqueta
    p.append(fuerte, ' ', valor)
    contenedor.append(p)
  }
  function seccion(titulo) {
    const h = document.createElement('h4')
    h.textContent = titulo
    panel.append(h)
  }
  if (guia.marca) linea('Firma', guia.marca)
  if (guia.seleccionPareja) {
    seccion('Cómo comprobar la pareja')
    const lista = document.createElement('ol')
    for (const paso of guia.seleccionPareja) {
      const item = document.createElement('li')
      item.textContent = paso
      lista.append(item)
    }
    panel.append(lista)
    linea('Encuadre', guia.encuadre)
  }
  seccion('Imágenes que debes buscar')
  for (const imagen of Object.values(guia.imagenes)) {
    const bloque = document.createElement('article')
    const variable = document.createElement('code')
    variable.textContent = imagen.variable
    bloque.append(variable)
    const tipo = imagen.transparenciaObligatoria ? 'Recorte con transparencia' : 'Imagen completa'
    linea(tipo, '· ' + imagen.tamanoObjetivoPx.join(' × ') + ' px', bloque)
    linea('Busca', imagen.buscar, bloque)
    linea('Fondo', imagen.fondo, bloque)
    linea('Encuadre', imagen.encuadre, bloque)
    if (imagen.espejoHorizontal) linea('Orientación', 'La capa refleja el original horizontalmente.', bloque)
    linea('Descarta la imagen si', imagen.descartarSi[0].toLowerCase() + imagen.descartarSi.slice(1), bloque)
    linea('Búsqueda sugerida', imagen.consulta, bloque)
    panel.append(bloque)
  }
  seccion('Textos y longitud sugerida')
  for (const [clave, texto] of Object.entries(guia.textos)) {
    linea(clave, texto.contenido + ' Hasta ' + texto.maxCaracteresSugerido + ' caracteres.')
  }
  seccion('Colores')
  linea('Recomendación', catalogo.paleta)
  for (const [clave, uso] of Object.entries(guia.colores)) linea(clave, uso)
  seccion('Al adaptar el diseño')
  linea('', guia.adaptacion)
  linea('A 320 px', guia.comprobarA320px)
}

function mostrarGuia(activa) {
  elemento('guia').hidden = !activa
  elemento('personalizacion').hidden = activa
  elemento('restablecer').hidden = activa
  elemento('personalizar').setAttribute('aria-pressed', !activa)
  elemento('verGuia').setAttribute('aria-pressed', activa)
  editor.querySelector('.ajustes').scrollTop = 0
}

function controlEncuadre(contenedor, campo, ajuste) {
  const controles = [
    ['x','Eje X',0,100,1],
    ['y','Eje Y',0,100,1],
    ['zoom','Zoom',1,3,.01]
  ]
  for (const [clave,nombre,min,max,step] of controles) {
    const fila = document.createElement('label')
    fila.className = 'control-encuadre'
    fila.textContent = nombre
    const input = document.createElement('input')
    Object.assign(input,{type:'range',min,max,step,value:ajuste[clave],name:campo+'-'+clave})
    input.setAttribute('aria-label',nombre+' de la imagen '+campo)
    const salida = document.createElement('output')
    function mostrar() {
      salida.textContent = clave === 'zoom' ? Number(input.value).toFixed(2)+'×' : input.value+'%'
    }
    input.oninput = () => {
      ajuste[clave] = Number(input.value)
      mostrar()
      actualizarVista()
    }
    mostrar()
    fila.append(input,salida)
    contenedor.append(fila)
  }
}

function mostrarEjemplos(plantilla, datos) {
  const grupo = elemento('variantes')
  grupo.replaceChildren()
  grupo.hidden = !plantilla.ejemplos?.length
  for (const ejemplo of plantilla.ejemplos || []) {
    const boton = document.createElement('button')
    boton.textContent = ejemplo.nombre
    const mismoFondo = datos.imagenes.fondo === ejemplo.datos.imagenes.fondo
    boton.setAttribute('aria-pressed', mismoFondo)
    boton.onclick = () => {
      Object.assign(datos.textos, ejemplo.datos.textos)
      Object.assign(datos.imagenes, ejemplo.datos.imagenes)
      abrir(actual,datos)
    }
    grupo.append(boton)
  }
}

function construirCampos(datos) {
  const contenedor = elemento('campos')
  contenedor.replaceChildren()
  const plantilla = plantillas.get(datos.id)
  elemento('modoMarca').hidden = !datos.marca
  if (datos.marca) {
    const selector = elemento('firma')
    selector.value = datos.marca
    selector.onchange = () => {
      datos.marca = selector.value
      construirCampos(datos)
      actualizarVista()
    }
  }
  const etiquetas = {textos:'Textos', colores:'Colores recomendados', imagenes:'Imágenes'}
  for (const [grupo,titulo] of Object.entries(etiquetas)) {
    const subtitulo = document.createElement('h4')
    subtitulo.textContent = titulo
    contenedor.append(subtitulo)
    if (grupo === 'imagenes' && datos.encuadre) {
      const ayuda = document.createElement('p')
      ayuda.className = 'ayuda'
      ayuda.textContent = 'Alinea ojos, nariz y boca. Aumenta el zoom para desplazar el recorte por los ejes X e Y.'
      contenedor.append(ayuda)
    }
    for (const clave of Object.keys(plantilla.datos[grupo])) {
      if (!NodeAtlas.activo(datos,grupo,clave)) continue
      const fila = document.createElement('label')
      fila.className = 'campo'
      const nombre = clave.replace(/([A-Z]|\d)/g,' $1').replace('linea','línea').replace('anio','año').toLowerCase()
      const rotulo = {enfasis:'Énfasis',epiteto:'Epíteto',edicion:'Edición'}
      fila.textContent = rotulo[clave] || nombre[0].toUpperCase()+nombre.slice(1)
      const input = document.createElement('input')
      input.type = {textos:'text',colores:'color',imagenes:'file'}[grupo]
      input.name = clave
      if (grupo === 'imagenes') {
        input.accept = 'image/jpeg,image/png,image/webp,image/avif'
        input.addEventListener('change', async () => {
          const file = input.files[0]
          if (!file) return
          try {
            const ruta = await cargarFoto(file)
            if (actual.id !== datos.id || !input.isConnected || input.files[0] !== file) return
            datos.imagenes[clave] = ruta
            if (plantilla.ejemplos) mostrarEjemplos(plantilla,datos)
            actualizarVista()
          } catch (error) {
            notificar(error.message,'error')
          }
        })
      } else {
        input.value = datos[grupo][clave]
        if (grupo === 'textos' && plantilla.guia.textos[clave].opcional) input.placeholder = 'Opcional'
        input.addEventListener('input', () => {
          datos[grupo][clave] = input.value
          actualizarVista()
        })
      }
      fila.append(input)
      contenedor.append(fila)
      if (grupo === 'textos' && clave === 'titular' && plantilla.guia.textos[clave].opcional) {
        const mostrar = document.createElement('label')
        mostrar.className = 'opcional'
        const control = document.createElement('input')
        control.type = 'checkbox'
        control.checked = Boolean(input.value)
        let guardado = input.value || plantilla.datos.textos[clave]
        input.addEventListener('input', () => {
          control.checked = Boolean(input.value.trim())
          if (control.checked) guardado = input.value
        })
        control.onchange = () => {
          input.value = control.checked ? guardado : ''
          datos.textos[clave] = input.value
          actualizarVista()
        }
        mostrar.append(control,'Mostrar titular')
        contenedor.append(mostrar)
      }
      if (grupo === 'imagenes') {
        const ayuda = document.createElement('p')
        const imagen = plantillas.get(datos.id).guia.imagenes[clave]
        ayuda.className = 'ayuda archivo'
        ayuda.textContent = (imagen.transparenciaObligatoria ? 'Sin fondo · ' : '') + imagen.buscar
        contenedor.append(ayuda)
        if (datos.encuadre?.[clave]) controlEncuadre(contenedor,clave,datos.encuadre[clave])
      }
    }
    if (grupo === 'colores') {
      const restaurar = document.createElement('button')
      restaurar.className = 'boton-secundario'
      restaurar.textContent = 'Restaurar solo la paleta'
      restaurar.onclick = () => {
        datos.colores = {...plantilla.datos.colores}
        for (const [clave,valor] of Object.entries(datos.colores)) {
          contenedor.querySelector('input[type=color][name="'+clave+'"]').value = valor
        }
        actualizarVista()
      }
      contenedor.append(restaurar)
    }
    if (grupo === 'textos') {
      const ayuda = document.createElement('p')
      ayuda.className = 'ayuda'
      ayuda.textContent = 'Usa *palabras* para destacar un término.'
      contenedor.append(ayuda)
    }
  }
}

function abrir(ficha, datos) {
  actual = ficha
  const id = ficha.id
  if (datos || !cambios.has(id)) cambios.set(id,structuredClone(datos || plantillas.get(id).datos))
  elemento('nombre').textContent = ficha.nombre
  elemento('numero').textContent = tarjetas.get(id).querySelector('.numero').textContent
  elemento('formato').textContent = ficha.formato
  elemento('descripcion').textContent = ficha.descripcion
  for (const [campo, texto] of [['usar',ficha.usarSi],['evitar',ficha.evitarSi]]) {
    elemento(campo).textContent = texto[0].toLowerCase() + texto.slice(1)
  }
  elemento('anterior').disabled = elemento('siguiente').disabled = visibles.length < 2
  notificar('','error')
  notificar('','avisoPareja')
  mostrarEjemplos(plantillas.get(id),cambios.get(id))
  construirCampos(cambios.get(id))
  construirGuia(plantillas.get(id).guia)
  if (!editor.open) mostrarGuia(false)
  const muestra = tarjetas.get(id).querySelector('canvas')
  if (muestra) {
    const provisional = muestra.cloneNode()
    provisional.getContext('2d').drawImage(muestra,0,0)
    lienzo.replaceChildren(provisional)
  } else {
    lienzo.replaceChildren()
  }
  actualizarVista()
  if (!editor.open) editor.showModal()
  editor.scrollTop = editor.querySelector('.vista').scrollTop = editor.querySelector('.ajustes').scrollTop = 0
}

function mover(paso) {
  if (visibles.length > 1) abrir(visibles[(visibles.indexOf(actual)+paso+visibles.length)%visibles.length])
}

function limpiar() {
  formato = busqueda.value = familia.value = ''
  filtrar()
}

async function importar() {
  try {
    const entrada = JSON.parse(await archivo.files[0].text())
    const datos = entrada.datos ?? entrada
    const ficha = catalogo.plantillas.find(f => f.id === datos?.id)
    if (!ficha) throw Error('El JSON debe indicar un ID del catálogo, por ejemplo "miniatura3".')
    const plantilla = plantillas.get(ficha.id)
    const resultado = NodeAtlas.combinar(plantilla,datos)
    if (!visibles.includes(ficha)) {
      categoria = ''
      limpiar()
    }
    notificar('')
    abrir(ficha,resultado)
  } catch (error) {
    notificar('Revisa el archivo. ' + error.message)
  } finally {
    archivo.value = ''
  }
}

function eventos() {
  for (const boton of categorias) {
    boton.onclick = () => {
      categoria = boton.dataset.categoria
      limpiar()
    }
  }
  for (const boton of botones) boton.onclick = () => {
    formato = boton.dataset.formato
    filtrar()
  }
  busqueda.oninput = filtrar
  familia.onchange = filtrar
  elemento('limpiar').onclick = () => {
    categoria = ''
    limpiar()
  }
  elemento('verGuia').onclick = () => mostrarGuia(true)
  elemento('personalizar').onclick = () => mostrarGuia(false)
  elemento('catalogo').onclick = () => {
    const fichas = catalogo.plantillas.map(ficha => {
      const {datos, guia} = plantillas.get(ficha.id)
      return {...ficha, datos, guia}
    })
    guardarJSON('catalogo.json', {...catalogo, plantillas:fichas})
  }
  elemento('subir').onclick = () => archivo.click()
  archivo.onchange = importar
  elemento('anterior').onclick = () => mover(-1)
  elemento('siguiente').onclick = () => mover(1)
  elemento('cerrarEditor').onclick = () => editor.close()
  elemento('restablecer').onclick = () => abrir(actual,plantillas.get(actual.id).datos)
  elemento('escala').onclick = () => {
    const reducido = lienzo.classList.toggle('pequeno')
    elemento('escala').textContent = reducido ? 'Ampliar' : 'Ver a 320 px'
  }
  elemento('datos').onclick = () => {
    const datos = cambios.get(actual.id)
    guardarJSON(actual.id+'-datos.json', {...datos, guia:plantillas.get(actual.id).guia})
  }
  elemento('png').onclick = () => {
    const nombre = actual.id+'.png'
    try {
      lienzo.querySelector('canvas').toBlob(blob => {
        if (blob) descargar(nombre,blob)
        else notificar('No se pudo guardar la imagen.','error')
      })
    } catch {
      notificar('Para exportar, elige imágenes locales o de un servidor que permita su uso.','error')
    }
  }
  document.addEventListener('keydown', event => {
    if (event.target.matches('input,select,textarea') || event.ctrlKey || event.metaKey) return
    if (editor.open) {
      if (event.key === 'ArrowRight') mover(1)
      if (event.key === 'ArrowLeft') mover(-1)
    } else if (event.key === '/') {
      event.preventDefault()
      busqueda.focus()
    }
  })
}

async function iniciar() {
  if (location.protocol === 'file:') {
    await new Promise((resolve,reject) => {
      const script = document.createElement('script')
      script.src = 'portatil.js'
      script.onload = resolve
      script.onerror = () => reject(Error('Ejecuta node empaquetar.mjs para preparar la versión sin servidor.'))
      document.head.append(script)
    })
  }
  catalogo = await NodeAtlas.leer('catalogo.json')
  const estilos = new Set(catalogo.plantillas.map(f => f.familia))
  for (const estilo of estilos) familia.add(new Option(estilo,estilo))
  const recetas = await Promise.all(catalogo.plantillas.map(f => NodeAtlas.leer(f.archivo)))
  catalogo.plantillas.forEach((ficha,indice) => plantillas.set(ficha.id,recetas[indice]))
  const prioridad = ficha => {
    if (catalogo.destacadas.includes(ficha.id)) return 0
    return ficha.formato === '16:9' ? 1 : 2
  }
  ordenGaleria = [...catalogo.plantillas].sort((a,b) => prioridad(a)-prioridad(b))
  ordenGaleria.forEach(crearTarjeta)
  eventos()
  function filtroInicial() {
    const slug = location.hash.slice(1).toLowerCase()
    categoria = [...categorias].find(b => b.dataset.categoria.toLowerCase() === slug)?.dataset.categoria || ''
    formato = busqueda.value = ''
    familia.value = slug === 'nuevas' ? 'nuevas' : ''
    filtrar()
  }
  filtroInicial()
  window.addEventListener('hashchange', filtroInicial)
  const orden = [...visibles, ...catalogo.plantillas.filter(f => !visibles.includes(f))]
  for (const ficha of orden) {
    try {
      const canvas = await NodeAtlas.render(plantillas.get(ficha.id))
      if (!cambios.has(ficha.id)) mostrarTarjeta(ficha,canvas)
    } catch (error) {
      tarjetas.get(ficha.id).querySelector('.muestra').textContent = error.message
    }
  }
}
iniciar().catch(error => notificar(error.message))
