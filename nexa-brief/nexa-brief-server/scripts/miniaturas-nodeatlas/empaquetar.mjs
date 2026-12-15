// Instantánea local para navegadores que restringen fetch y el canvas en file://.
import { readFile, writeFile } from 'node:fs/promises'

const base = new URL('.',import.meta.url)
const leer = nombre => readFile(new URL(nombre,base))
const archivos = {}
const imagenes = {}

async function incluir(archivo) {
  const contenido = JSON.parse(await leer(archivo))
  archivos[archivo] = contenido
  return contenido
}

const catalogo = await incluir('catalogo.json')
const ejemplo = JSON.parse(await leer('ejemplo.json'))
const demostraciones = [{ datos: ejemplo }]
for (const ficha of catalogo.plantillas) {
  const plantilla = await incluir(ficha.archivo)
  if (ficha.id !== plantilla.id || ficha.id !== plantilla.datos.id) {
    throw Error('Revisa el identificador de ' + ficha.archivo)
  }
  demostraciones.push(plantilla, ...(plantilla.ejemplos || []))
}
for (const plantilla of demostraciones) {
  for (const ruta of Object.values(plantilla.datos.imagenes)) {
    if (imagenes[ruta] || /^(https?:|data:)/i.test(ruta)) continue
    const extension = ruta.split('.').pop().toLowerCase().replace(/^jpg$/, 'jpeg')
    imagenes[ruta] = 'data:image/' + extension + ';base64,' + (await leer(ruta)).toString('base64')
  }
}
await writeFile(new URL('portatil.js',base), 'window.portatil = ' + JSON.stringify({archivos,imagenes}) + ';\n')

