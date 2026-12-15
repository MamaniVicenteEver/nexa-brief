/* Motor de miniaturas. Las coordenadas son porcentajes del lienzo. */
(() => {
  const fuentes = ['Anton', 'Barlow', 'Oswald']
  const cache = new Map()
  let tipografias

  function cargarImagen(ruta) {
    if (typeof ruta !== 'string' || !ruta.trim()) throw Error('Falta una imagen')
    if (cache.has(ruta)) return cache.get(ruta)
    const img = new Image()
    if (/^https?:/i.test(ruta)) img.crossOrigin = 'anonymous'
    img.src = window.portatil?.imagenes[ruta] ?? ruta
    const lista = img.decode().then(() => img).catch(() => {
      cache.delete(ruta)
      throw Error('No se pudo cargar la imagen ' + ruta.slice(0, 90))
    })
    if (!ruta.startsWith('data:')) cache.set(ruta, lista)
    return lista
  }

  function activo(datos, grupo, clave) {
    if (grupo === 'imagenes' && clave === 'logo') return datos.marca === 'logo'
    if (grupo === 'textos' && clave === 'marca' && datos.marca) return datos.marca === 'texto'
    return true
  }

  function validar(plantilla, datos) {
    if (datos?.id !== plantilla.id) throw Error('El ID de la miniatura no coincide')
    if (plantilla.datos.marca && !['logo','texto','ninguna'].includes(datos.marca)) {
      throw Error('Elige logo, texto o ninguna en el campo marca.')
    }
    for (const grupo of ['textos', 'colores', 'imagenes']) {
      for (const clave of Object.keys(plantilla.datos[grupo])) {
        const valor = datos[grupo]?.[clave]
        if (!activo(datos,grupo,clave)) continue
        const opcional = grupo === 'textos' && plantilla.guia?.textos[clave]?.opcional
        if (typeof valor !== 'string' || (!valor.trim() && !opcional)) throw Error('Revisa el campo ' + clave)
        if (grupo === 'colores' && !/^#[a-f\d]{6}$/i.test(valor)) {
          throw Error('Se necesita un color hexadecimal de seis cifras en ' + clave)
        }
      }
    }
  }

  function recortar(ctx, puntos, ancho, alto) {
    ctx.beginPath()
    for (const [x,y] of puntos) ctx.lineTo(x * ancho / 100, y * alto / 100)
    ctx.closePath()
    ctx.clip()
  }

  function foto(ctx, imagen, capa, w, h, encuadre) {
    if (!capa.silueta) {
      ctx.beginPath()
      ctx.rect(0,0,w,h)
      ctx.clip()
    }
    const [fx, fy] = encuadre ? [encuadre.x / 100, encuadre.y / 100] : capa.foco || [0.5, 0.5]
    const escala = Math.max(w / imagen.width, h / imagen.height) * (encuadre?.zoom ?? capa.zoom ?? 1)
    const ancho = imagen.width * escala
    const alto = imagen.height * escala
    if (capa.filtro) ctx.filter = capa.filtro
    if (capa.sombra) {
      ctx.shadowColor = '#000b'
      ctx.shadowBlur = capa.sombra
    }
    if (capa.espejo) {
      ctx.translate(w, 0)
      ctx.scale(-1, 1)
    }
    let fuente = imagen
    if (capa.suavizarBorde) {
      // Fundir solo el borde del hombro, sin tocar el fondo ni el rostro.
      fuente = document.createElement('canvas')
      fuente.width = imagen.width
      fuente.height = imagen.height
      const recorte = fuente.getContext('2d')
      recorte.drawImage(imagen,0,0)
      recorte.globalCompositeOperation = 'destination-in'
      const mascara = recorte.createLinearGradient(0,0,imagen.width*.15,0)
      mascara.addColorStop(0,'transparent')
      mascara.addColorStop(1,'black')
      recorte.fillStyle = mascara
      recorte.fillRect(0,0,imagen.width,imagen.height)
    }
    ctx.drawImage(fuente, (w - ancho) * fx, (h - alto) * fy, ancho, alto)
  }

  function escribir(ctx, contenido, estilo, w, h, colores) {
    const familia = estilo.fuente || 'Anton'
    const cuerpo = 160
    ctx.font = (familia === 'serif' ? 'bold ' : '') + cuerpo + 'px ' + familia
    ctx.lineJoin = 'round'
    const partes = contenido.split('*')
    const ancho = partes.reduce((s, texto) => s + ctx.measureText(texto).width, 0)
    const medidas = ctx.measureText(contenido.replaceAll('*',''))
    const altura = medidas.actualBoundingBoxAscent + medidas.actualBoundingBoxDescent
    if (!altura || !ancho) return
    const sy = Math.min(h / altura, w / ancho / (estilo.minimo ?? .58))
    const sx = Math.min(w / ancho, sy * (estilo.maximo ?? 1.46))
    const margen = (w - ancho * sx) * ({centro: .5, derecha: 1}[estilo.alinear] || 0)
    ctx.save()
    ctx.translate(margen, (h - altura * sy) / 2 + medidas.actualBoundingBoxAscent * sy)
    ctx.scale(sx, sy)
    ctx.lineWidth = estilo.borde ?? 0
    ctx.strokeStyle = estilo.tinta || '#100d0b'
    const sombra = estilo.sombra ?? 7
    if (sombra) {
      ctx.shadowColor = '#080404e6'
      ctx.shadowBlur = sombra
      ctx.shadowOffsetY = sombra * .55
    }
    for (const [i, fragmento] of partes.entries()) {
      if (estilo.borde) ctx.strokeText(fragmento, 0, 0)
      ctx.fillStyle = i % 2 ? colores[estilo.enfasis || 'acento'] : colores[estilo.color || 'texto'] || estilo.color
      ctx.fillText(fragmento, 0, 0)
      ctx.translate(ctx.measureText(fragmento).width, 0)
    }
    ctx.restore()
  }

  // La misma semilla da el mismo borde rasgado en la tarjeta y en la exportación.
  function rasgar(ctx, puntos, w, h) {
    ctx.beginPath()
    let semilla = 827
    for (let i = 0; i < puntos.length; i++) {
      const [x,y] = puntos[i]
      const [a,b] = puntos[(i + 1) % puntos.length]
      ctx.lineTo(x*w/100, y*h/100)
      if (a === x || b === y) continue
      const n = Math.ceil(Math.hypot((a-x)*w,(b-y)*h) / 480)
      for (let j=1; j<n; j++) {
        semilla = semilla * 16807 % 2147483647
        const delta = (semilla/2147483647 - .5) * 10 + Math.sin(j*.31)*2
        ctx.lineTo((x+(a-x)*j/n)*w/100+delta, (y+(b-y)*j/n)*h/100-delta)
      }
    }
    ctx.closePath()
    ctx.clip()
  }

  function papel(ctx, w, h, color) {
    ctx.fillStyle = color
    ctx.fillRect(0,0,w,h)
    const grano = ctx.createImageData(128,128)
    for (let i = 0; i < grano.data.length; i+=4) {
      const tono = Math.sin(i*13.531)*43758.5453
      grano.data[i+3] = Math.floor((tono-Math.floor(tono))*29)
    }
    const tile = document.createElement('canvas')
    tile.width = tile.height = 128
    tile.getContext('2d').putImageData(grano,0,0)
    ctx.fillStyle = ctx.createPattern(tile,'repeat')
    ctx.fillRect(0,0,w,h)
  }

  function sello(ctx, datos, estilo, w, h) {
    const claro = estilo.color === 'texto'
    const tinta = datos.colores[estilo.color] ?? datos.colores.acento
    const fondo = datos.colores[estilo.letra] ?? estilo.letra ?? (claro ? datos.colores.acento : datos.colores.texto)
    const letras = {fuente:'Barlow', sombra:0, maximo:2, color:tinta}
    escribir(ctx,datos.textos.marca,letras,w,h*.62,datos.colores)
    ctx.translate(0,h*.67)
    ctx.fillStyle = tinta
    ctx.fillRect(0,0,w,h*.33)
    ctx.translate(w*.04,h*.036)
    escribir(ctx,datos.textos.canal,{...letras,color:fondo,alinear:'centro'},w*.92,h*.252,datos.colores)
  }

  // El resaltado se ajusta a cada línea y respeta la zona reservada al retrato.
  function franja(ctx, texto, capa, ancho, alto, colores) {
    if (!texto.trim()) return
    const margen = alto * .16
    const altura = alto - margen * 1.55
    ctx.font = '160px ' + capa.fuente
    const medidas = ctx.measureText(texto.replaceAll('*',''))
    const proporcion = altura / (medidas.actualBoundingBoxAscent + medidas.actualBoundingBoxDescent)
    const longitud = Math.min(ancho - 2*margen, medidas.width * proporcion * 1.06)
    ctx.fillStyle = colores[capa.fondo]
    ctx.fillRect(0,0,longitud + 2*margen,alto)
    ctx.translate(margen,margen*.72)
    escribir(ctx,texto,capa,longitud,altura,colores)
  }

  function emblema(ctx, logo, diametro, colores) {
    const radio = diametro / 2
    ctx.fillStyle = colores.acento
    ctx.strokeStyle = colores.texto
    ctx.lineWidth = diametro * .045
    ctx.beginPath()
    ctx.arc(radio,radio,radio,0,Math.PI*2)
    ctx.fill()
    ctx.stroke()
    const escala = diametro * .78 / Math.max(logo.width,logo.height)
    const w = logo.width * escala
    const h = logo.height * escala
    ctx.drawImage(logo,radio-w/2,radio-h/2,w,h)
  }

  function pintar(ctx, capa, datos, fotos, ancho, alto) {
    if (capa.siMarca && capa.siMarca !== datos.marca) return
    if (capa.siTexto && !datos.textos[capa.siTexto].trim()) return
    const [x,y,w,h] = (capa.caja || [0,0,100,100]).map((n,i)=>n*(i%2?alto:ancho)/100)
    const {colores, textos} = datos
    const color = colores[capa.color] || capa.color
    ctx.save()
    if (capa.recorte) recortar(ctx,capa.recorte,ancho,alto)
    if (capa.rasgado) rasgar(ctx,capa.rasgado,ancho,alto)
    ctx.translate(x,y)
    ctx.globalAlpha = capa.opacidad ?? 1
    if (capa.giro) {
      ctx.translate(w/2,h/2)
      ctx.rotate(capa.giro * Math.PI/180)
      ctx.translate(-w/2,-h/2)
    }
    if (capa.tipo === 'imagen') {
      foto(ctx,fotos[capa.campo],capa,w,h,datos.encuadre?.[capa.campo])
    } else if (capa.tipo === 'emblema') {
      emblema(ctx,fotos[capa.campo],Math.min(w,h),colores)
    } else if (capa.tipo === 'franja') {
      franja(ctx,textos[capa.campo],capa,w,h,colores)
    } else if (capa.tipo === 'punto') {
      ctx.beginPath()
      ctx.arc(0,0,capa.radio ?? 10,0,2*Math.PI)
      ctx.fillStyle = color
      ctx.strokeStyle = '#fff7d8'
      ctx.lineWidth = 4
      ctx.fill()
      ctx.stroke()
    } else if (capa.tipo === 'texto') {
      escribir(ctx,textos[capa.campo],capa,w,h,colores)
    } else if (capa.tipo === 'sello') {
      sello(ctx,datos,capa,w,h)
    } else if (capa.tipo === 'papel') {
      papel(ctx,w,h,color)
    } else if (capa.tipo === 'rotulo') {
      ctx.fillStyle = color
      ctx.fillRect(0,0,w,h)
      ctx.translate(w*.055,h*.135)
      escribir(ctx,textos[capa.campo],{...capa,color:capa.letra,alinear:'centro',sombra:0},w*.89,h*.73,colores)
    } else if (capa.tipo === 'bloque') {
      ctx.fillStyle = color
      ctx.fillRect(0,0,w,h)
    } else if (capa.tipo === 'degradado') {
      const gradiente = ctx.createLinearGradient(0,0,capa.vertical?0:w,capa.vertical?h:0)
      capa.pasos.forEach(([posicion,tinta])=>gradiente.addColorStop(posicion,tinta))
      ctx.fillStyle = gradiente
      ctx.fillRect(0,0,w,h)
    }
    ctx.restore()
  }

  async function render(plantilla, entrada = plantilla.datos) {
    const datos = combinar(plantilla,entrada)
    tipografias ??= Promise.all(fuentes.map(nombre=>document.fonts.load('64px ' + nombre)))
    const fotos = {}
    await Promise.all([tipografias, ...Object.keys(plantilla.datos.imagenes).map(async clave => {
      if (activo(datos,'imagenes',clave)) fotos[clave] = await cargarImagen(datos.imagenes[clave])
    })])
    const canvas = document.createElement('canvas')
    canvas.width = plantilla.resolucion[0]
    canvas.height = plantilla.resolucion[1]
    const ctx = canvas.getContext('2d')
    ctx.imageSmoothingQuality = 'high'
    for (const capa of plantilla.capas) pintar(ctx,capa,datos,fotos,canvas.width,canvas.height)
    const pareja = plantilla.guia?.pareja
    if (pareja) {
      const originales = pareja.filter(clave => datos.imagenes[clave] === plantilla.datos.imagenes[clave])
      if (originales.length === 1) {
        canvas.dataset.avisoPareja = 'La mitad ' + originales[0] + ' aún usa la imagen de muestra. Revisa que ambas imágenes cuenten la misma historia antes de exportar.'
      }
    }
    return canvas
  }

  async function leer(archivo) {
    if (window.portatil) return structuredClone(window.portatil.archivos[archivo])
    const respuesta = await fetch(archivo)
    if (!respuesta.ok) throw Error('No se pudo abrir ' + archivo)
    return respuesta.json()
  }

  function combinar(plantilla, datos) {
    if (datos?.id !== plantilla.id) throw Error('El ID de la miniatura no coincide')
    const resultado = structuredClone(plantilla.datos)
    for (const grupo of ['textos','colores','imagenes']) {
      for (const clave of Object.keys(resultado[grupo])) {
        if (!Object.hasOwn(datos[grupo] || {},clave)) continue
        const valor = datos[grupo][clave]
        if (grupo === 'colores' && (valor == null || valor === '')) continue
        resultado[grupo][clave] = valor
      }
    }
    if (resultado.marca) resultado.marca = datos.marca ?? resultado.marca
    for (const [lado, ajuste] of Object.entries(resultado.encuadre || {})) {
      for (const clave of ['x','y','zoom']) {
        const valor = datos.encuadre?.[lado]?.[clave] ?? ajuste[clave]
        const [min,max] = clave === 'zoom' ? [1,3] : [0,100]
        if (!Number.isFinite(valor) || valor < min || valor > max) {
          throw Error('Revisa ' + clave + ' del encuadre ' + lado + '. Admite valores de ' + min + ' a ' + max + '.')
        }
        ajuste[clave] = valor
      }
    }
    validar(plantilla,resultado)
    return resultado
  }

  async function crear(datos) {
    const catalogo = await leer('catalogo.json')
    const ficha = catalogo.plantillas.find(item => item.id === datos?.id)
    if (!ficha) throw Error('Plantilla desconocida')
    const plantilla = await leer(ficha.archivo)
    return render(plantilla,datos)
  }

  window.NodeAtlas = {crear, render, leer, combinar, activo}
})()
