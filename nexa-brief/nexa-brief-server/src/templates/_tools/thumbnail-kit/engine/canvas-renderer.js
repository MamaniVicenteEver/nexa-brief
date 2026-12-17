// Thumbnail layers use percentages of the canvas.
(() => {
  const fontFamilies = ['Anton', 'Barlow', 'Oswald', 'InterBlack', 'JetBrainsMono', 'Caveat']
  const cache = new Map()
  let fonts

  function loadImage(path) {
    if (typeof path !== 'string' || !path.trim()) throw Error('An image is missing')
    if (cache.has(path)) return cache.get(path)
    const img = new Image()
    if (/^https?:/i.test(path)) img.crossOrigin = 'anonymous'
    img.src = path
    const promise = img.decode().then(() => img).catch(() => {
      cache.delete(path)
      throw Error('Could not load image ' + path.slice(0, 90))
    })
    if (!path.startsWith('data:')) cache.set(path, promise)
    return promise
  }

  function isActive(inputs, group, key) {
    if (group === 'images' && key === 'logo') return inputs.brand === 'logo'
    if (group === 'texts' && key === 'brand' && inputs.brand) return inputs.brand === 'text'
    return true
  }

  function validate(recipe, inputs) {
    if (inputs?.id !== recipe.id) throw Error('Thumbnail ID does not match the recipe')
    if (recipe.inputs.brand && !['logo','text','none'].includes(inputs.brand)) {
      throw Error('Brand mode must be logo, text or none.')
    }
    for (const group of ['texts', 'colors', 'images']) {
      for (const key of Object.keys(recipe.inputs[group])) {
        const value = inputs[group]?.[key]
        if (!isActive(inputs,group,key)) continue
        const optional = group === 'texts' && recipe.guide?.texts[key]?.optional
        if (typeof value !== 'string' || (!value.trim() && !optional)) throw Error('Invalid field ' + key)
        if (group === 'colors' && !/^#[a-f\d]{6}$/i.test(value)) {
          throw Error('Expected a six-digit hex color for ' + key)
        }
      }
    }
  }

  function clipPolygon(ctx, points, width, height) {
    ctx.beginPath()
    for (const [x,y] of points) ctx.lineTo(x * width / 100, y * height / 100)
    ctx.closePath()
    ctx.clip()
  }

  function drawPhoto(ctx, image, layer, w, h, framing) {
    if (!layer.silhouette) {
      ctx.beginPath()
      ctx.rect(0,0,w,h)
      ctx.clip()
    }
    const [fx, fy] = framing ? [framing.x / 100, framing.y / 100] : layer.focus || [0.5, 0.5]
    const scale = Math.max(w / image.width, h / image.height) * (framing?.zoom ?? layer.zoom ?? 1)
    const width = image.width * scale
    const height = image.height * scale
    if (layer.filter) ctx.filter = layer.filter
    if (layer.shadow) {
      ctx.shadowColor = '#000b'
      ctx.shadowBlur = layer.shadow
    }
    if (layer.mirror) {
      ctx.translate(w, 0)
      ctx.scale(-1, 1)
    }
    let font = image
    if (layer.softEdge) {
      font = document.createElement('canvas')
      font.width = image.width
      font.height = image.height
      const clip = font.getContext('2d')
      clip.drawImage(image,0,0)
      clip.globalCompositeOperation = 'destination-in'
      const mask = clip.createLinearGradient(0,0,image.width*.15,0)
      mask.addColorStop(0,'transparent')
      mask.addColorStop(1,'black')
      clip.fillStyle = mask
      clip.fillRect(0,0,image.width,image.height)
    }
    ctx.drawImage(font, (w - width) * fx, (h - height) * fy, width, height)
  }

  function drawText(ctx, content, style, w, h, colors) {
    const family = style.font || 'Anton'
    const fontSize = 160
    ctx.font = (family === 'serif' ? 'bold ' : '') + fontSize + 'px ' + family
    ctx.lineJoin = 'round'
    const segments = content.split('*')
    const width = segments.reduce((s, text) => s + ctx.measureText(text).width, 0)
    const metrics = ctx.measureText(content.replaceAll('*',''))
    const textHeight = metrics.actualBoundingBoxAscent + metrics.actualBoundingBoxDescent
    if (!textHeight || !width) return
    const sy = Math.min(h / textHeight, w / width / (style.minimum ?? .58))
    const sx = Math.min(w / width, sy * (style.maximum ?? 1.46))
    const margin = (w - width * sx) * ({center: .5, right: 1}[style.align] || 0)
    ctx.save()
    ctx.translate(margin, (h - textHeight * sy) / 2 + metrics.actualBoundingBoxAscent * sy)
    ctx.scale(sx, sy)
    ctx.lineWidth = style.outline ?? 0
    ctx.strokeStyle = style.ink || '#100d0b'
    const shadow = style.shadow ?? 7
    if (shadow) {
      ctx.shadowColor = '#080404e6'
      ctx.shadowBlur = shadow
      ctx.shadowOffsetY = shadow * .55
    }
    for (const [i, segment] of segments.entries()) {
      if (style.outline) ctx.strokeText(segment, 0, 0)
      ctx.fillStyle = i % 2 ? colors[style.emphasis || 'accent'] : colors[style.color || 'text'] || style.color
      ctx.fillText(segment, 0, 0)
      ctx.translate(ctx.measureText(segment).width, 0)
    }
    ctx.restore()
  }

  function clipTornEdge(ctx, points, w, h) {
    ctx.beginPath()
    let seed = 827
    for (let i = 0; i < points.length; i++) {
      const [x,y] = points[i]
      const [a,b] = points[(i + 1) % points.length]
      ctx.lineTo(x*w/100, y*h/100)
      if (a === x || b === y) continue
      const n = Math.ceil(Math.hypot((a-x)*w,(b-y)*h) / 480)
      for (let j=1; j<n; j++) {
        seed = seed * 16807 % 2147483647
        const delta = (seed/2147483647 - .5) * 10 + Math.sin(j*.31)*2
        ctx.lineTo((x+(a-x)*j/n)*w/100+delta, (y+(b-y)*j/n)*h/100-delta)
      }
    }
    ctx.closePath()
    ctx.clip()
  }

  function paper(ctx, w, h, color) {
    ctx.fillStyle = color
    ctx.fillRect(0,0,w,h)
    const grain = ctx.createImageData(128,128)
    for (let i = 0; i < grain.data.length; i+=4) {
      const tone = Math.sin(i*13.531)*43758.5453
      grain.data[i+3] = Math.floor((tone-Math.floor(tone))*29)
    }
    const tile = document.createElement('canvas')
    tile.width = tile.height = 128
    tile.getContext('2d').putImageData(grain,0,0)
    ctx.fillStyle = ctx.createPattern(tile,'repeat')
    ctx.fillRect(0,0,w,h)
  }

  function seal(ctx, inputs, style, w, h) {
    const light = style.color === 'text'
    const ink = inputs.colors[style.color] ?? inputs.colors.accent
    const background = inputs.colors[style.ink] ?? style.ink ?? (light ? inputs.colors.accent : inputs.colors.text)
    const textStyle = {font:style.font || 'Barlow', shadow:0, maximum:2, color:ink}
    drawText(ctx,inputs.texts.brand,textStyle,w,h*.62,inputs.colors)
    ctx.translate(0,h*.67)
    ctx.fillStyle = ink
    ctx.fillRect(0,0,w,h*.33)
    ctx.translate(w*.04,h*.036)
    drawText(ctx,inputs.texts.channel,{...textStyle,color:background,align:'center'},w*.92,h*.252,inputs.colors)
  }

  function ribbon(ctx, text, layer, width, height, colors) {
    if (!text.trim()) return
    const margin = height * .16
    const textHeight = height - margin * 1.55
    ctx.font = '160px ' + layer.font
    const metrics = ctx.measureText(text.replaceAll('*',''))
    const ratio = textHeight / (metrics.actualBoundingBoxAscent + metrics.actualBoundingBoxDescent)
    const length = Math.min(width - 2*margin, metrics.width * ratio * 1.06)
    ctx.fillStyle = colors[layer.background]
    ctx.fillRect(0,0,length + 2*margin,height)
    ctx.translate(margin,margin*.72)
    drawText(ctx,text,layer,length,textHeight,colors)
  }

  function emblem(ctx, logo, diameter, colors) {
    const radius = diameter / 2
    ctx.fillStyle = colors.accent
    ctx.strokeStyle = colors.text
    ctx.lineWidth = diameter * .045
    ctx.beginPath()
    ctx.arc(radius,radius,radius,0,Math.PI*2)
    ctx.fill()
    ctx.stroke()
    const scale = diameter * .78 / Math.max(logo.width,logo.height)
    const w = logo.width * scale
    const h = logo.height * scale
    ctx.drawImage(logo,radius-w/2,radius-h/2,w,h)
  }

  function grid(ctx, w, h, ink, step) {
    ctx.fillStyle = ink
    ctx.beginPath()
    for (let y = step / 2; y < h; y += step) {
      for (let x = step / 2; x < w; x += step) {
        ctx.moveTo(x+1.35,y)
        ctx.arc(x,y,1.35,0,Math.PI*2)
      }
    }
    ctx.fill()
  }

  function stroke(ctx,layer,w,h,ink) {
    ctx.scale(w/1280,h/720)
    ctx.lineCap = ctx.lineJoin = 'round'
    ctx.lineWidth = layer.thickness ?? 4
    ctx.strokeStyle = ctx.fillStyle = ink
    ctx.setLineDash(layer.dashes || [])
    const path = new Path2D(layer.stroke)
    if (layer.fill) ctx.fill(path)
    else ctx.stroke(path)
  }

  function waveform(ctx,w,h,ink) {
    const center = h/2
    ctx.lineCap = 'round'
    ctx.strokeStyle = ink
    ctx.lineWidth = w / 135
    ctx.beginPath()
    for (let i = 0; i <= 108; i++) {
      const x = i/108
      const peak = Math.pow(Math.cos(12*x - 1.1),6)
      const amplitude = (.025 + (.2 + .8*peak) * (.2 + .8*Math.abs(Math.sin(i*5.31)))) * Math.sin(x*Math.PI)
      const a = Math.max(1, amplitude*center)
      ctx.moveTo(x*w, center-a)
      ctx.lineTo(x*w, center+a)
    }
    ctx.stroke()
  }

  function keycap(ctx,inputs,layer,w,h) {
    const {accent,ink} = inputs.colors
    const r = h*.15
    const height = h*.8
    function face(x,y,width,textHeight,color) {
      ctx.beginPath()
      ctx.roundRect(x,y,width,textHeight,r)
      ctx.fillStyle = color
      ctx.fill()
    }
    ctx.shadowColor = accent+'52'
    ctx.shadowBlur = h*.52
    face(0,0,w,h,accent)
    ctx.shadowBlur = 0
    const bevel = ctx.createLinearGradient(0,0,w,0)
    for (const [p,c] of [[0,'#0004'],[.06,'#0008'],[.84,'#0007'],[1,'#0004']]) bevel.addColorStop(p,c)
    face(0,0,w,h,bevel)
    face(1,0,w-2,height,accent)
    const light = ctx.createLinearGradient(0,0,0,height)
    light.addColorStop(0,'#ffffff94')
    light.addColorStop(.18,'#ffffff08')
    light.addColorStop(1,'#00000008')
    face(1,0,w-2,height,light)
    ctx.strokeStyle = '#ffffff75'
    ctx.lineWidth = 2
    ctx.stroke()
    ctx.translate(w*.05,height*.16)
    drawText(ctx,inputs.texts[layer.field],{...layer,color:ink,shadow:0,align:'center'},w*.90,height*.68,inputs.colors)
  }

  // Reproduce the seeded Binary glyphs from the authoring gallery.
  function glyphPath({mode, area, seed = 1, density = 1, wave, orbit}) {
    if (!['mask', 'frame', 'dust'].includes(mode) ||
        area?.length !== 4 || !area.every(Number.isFinite) || area[2] <= 0 || area[3] <= 0) {
      throw Error('Invalid glyph mode or area')
    }
    const [left, top, width, height] = area
    const random = () => (seed = seed * 16807 % 2147483647) / 2147483647
    const mask = mode === 'mask'
    // Opposite winding lets the glyphs reveal the layers underneath the mask.
    const paths = mask ? ['M'+left+' '+top+'v'+height+'h'+width+'v-'+height+'Z'] : []
    const dx = mask ? 6 : 9
    const dy = mask ? 8 : 12
    for (let y = top; y <= top + height - dy; y += dy) {
      for (let x = left; x <= left + width - dx; x += dx) {
        if (mode === 'frame' && x > left && y > top &&
            x + 2*dx <= left + width && y + 2*dy <= top + height) continue
        let probability = density
        if (wave) {
          const [axis, amplitude, period, spread] = wave
          const distance = y - axis - amplitude * Math.sin((x - left) / period)
          probability *= Math.exp(-((distance / spread) ** 2))
        }
        if (orbit) {
          const [cx, cy, radius, spread] = orbit
          const distance = Math.hypot(x - cx,y - cy) - radius
          probability *= Math.exp(-((distance / spread) ** 2))
        }
        if (random() > probability) continue
        const digit = random()
        const start = 'M'+x+' '+y
        if (digit < (mask ? .022 : .33)) {
          paths.push(start+'m2 3h2v2h-2Z')
        } else if (digit < .59) {
          paths.push(start+'m1 0h3l1 1v5l-1 1h-3l-1-1v-5Zm1 2v3h1v-3Z')
        } else {
          paths.push(start+'m0 2l2-2h2v5h1v2h-5v-2h2v-2l-2 1Z')
        }
      }
    }
    return paths.join('')
  }

  function drawLayer(ctx, layer, inputs, photos, width, height) {
    if (layer.whenDetail && !inputs.details?.[layer.whenDetail]) return
    if (layer.whenBrand && layer.whenBrand !== inputs.brand) return
    if (layer.whenText && !inputs.texts[layer.whenText].trim()) return
    const [x,y,w,h] = (layer.box || [0,0,100,100]).map((n,i)=>n*(i%2?height:width)/100)
    const {colors, texts} = inputs
    const color = colors[layer.color] || layer.color
    ctx.save()
    if (layer.clip) clipPolygon(ctx,layer.clip,width,height)
    if (layer.torn) clipTornEdge(ctx,layer.torn,width,height)
    ctx.translate(x,y)
    ctx.globalAlpha = layer.opacity ?? 1
    if (layer.rotation) {
      ctx.translate(w/2,h/2)
      ctx.rotate(layer.rotation * Math.PI/180)
      ctx.translate(-w/2,-h/2)
    }
    if (layer.blend) ctx.globalCompositeOperation = layer.blend
    if (layer.spacing) {
      ctx.letterSpacing = layer.spacing + 'px'
      ctx.wordSpacing = '12px'
    }
    if (layer.type === 'glyphs') {
      if (layer.mode === 'mask') ctx.globalCompositeOperation = 'source-atop'
      stroke(ctx, {...layer, stroke:glyphPath(layer), fill:true}, w, h, color)
    } else if (layer.type === 'grid') {
      grid(ctx,w,h,color,layer.step ?? 24)
    } else if (layer.type === 'stroke') {
      stroke(ctx,layer,w,h,color)
    } else if (layer.type === 'waveform') {
      waveform(ctx,w,h,color)
    } else if (layer.type === 'keycap') {
      keycap(ctx,inputs,layer,w,h)
    } else if (layer.type === 'image') {
      drawPhoto(ctx,photos[layer.field],layer,w,h,inputs.framing?.[layer.field])
    } else if (layer.type === 'emblem') {
      emblem(ctx,photos[layer.field],Math.min(w,h),colors)
    } else if (layer.type === 'ribbon') {
      ribbon(ctx,texts[layer.field],layer,w,h,colors)
    } else if (layer.type === 'dot') {
      ctx.beginPath()
      ctx.arc(0,0,layer.radius ?? 10,0,2*Math.PI)
      ctx.fillStyle = color
      ctx.strokeStyle = '#fff7d8'
      ctx.lineWidth = 4
      ctx.fill()
      ctx.stroke()
    } else if (layer.type === 'text') {
      drawText(ctx,texts[layer.field],layer,w,h,colors)
    } else if (layer.type === 'seal') {
      seal(ctx,inputs,layer,w,h)
    } else if (layer.type === 'paper') {
      paper(ctx,w,h,color)
    } else if (layer.type === 'label') {
      ctx.fillStyle = color
      ctx.fillRect(0,0,w,h)
      ctx.translate(w*.055,h*.135)
      drawText(ctx,texts[layer.field],{...layer,color:layer.ink,align:'center',shadow:0},w*.89,h*.73,colors)
    } else if (layer.type === 'block') {
      ctx.fillStyle = color
      ctx.fillRect(0,0,w,h)
    } else if (layer.type === 'gradient') {
      const gradiente = ctx.createLinearGradient(0,0,layer.vertical?0:w,layer.vertical?h:0)
      layer.stops.forEach(([position,ink,alfa=''])=>gradiente.addColorStop(position,(colors[ink] || ink)+alfa))
      ctx.fillStyle = gradiente
      ctx.fillRect(0,0,w,h)
    }
    ctx.restore()
  }

  async function render(recipe, overrides = recipe.inputs) {
    const inputs = mergeInputs(recipe,overrides)
    fonts ??= Promise.all(fontFamilies.map(name=>document.fonts.load('64px ' + name)))
    const historicalFont = recipe.layers.some(layer => layer.font === 'PlayfairItalica')
      ? document.fonts.load('64px PlayfairItalica') : null
    const photos = {}
    const recipeFonts = new Set(recipe.layers.map(layer => layer.font).filter(Boolean))
    await Promise.all([fonts, historicalFont, ...Array.from(recipeFonts, name => document.fonts.load('64px ' + name)),
      ...Object.keys(recipe.inputs.images).map(async key => {
      if (isActive(inputs,'images',key)) photos[key] = await loadImage(inputs.images[key])
    })])
    const canvas = document.createElement('canvas')
    canvas.width = recipe.size[0]
    canvas.height = recipe.size[1]
    const ctx = canvas.getContext('2d')
    ctx.imageSmoothingQuality = 'high'
    for (const layer of recipe.layers) drawLayer(ctx,layer,inputs,photos,canvas.width,canvas.height)
    const pair = recipe.guide?.pair
    if (pair) {
      const originales = pair.filter(key => inputs.images[key] === recipe.inputs.images[key])
      if (originales.length === 1) {
        canvas.dataset.avisoPareja = 'The ' + originales[0] + ' aún usa la image de muestra. Invalid que ambas imágenes cuenten la misma historia before de exportar.'
      }
    }
    return canvas
  }

  function mergeInputs(recipe, inputs) {
    if (inputs?.id !== recipe.id) throw Error('Thumbnail ID does not match the recipe')
    const result = structuredClone(recipe.inputs)
    for (const group of ['texts','colors','images']) {
      for (const key of Object.keys(result[group])) {
        if (!Object.hasOwn(inputs[group] || {},key)) continue
        const value = inputs[group][key]
        if (group === 'colors' && (value == null || value === '')) continue
        result[group][key] = value
      }
    }
    if (result.brand) result.brand = inputs.brand ?? result.brand
    for (const key of Object.keys(result.details || {})) {
      const value = inputs.details?.[key] ?? result.details[key]
      if (typeof value !== 'boolean') throw Error('Expected true or false for details.' + key)
      result.details[key] = value
    }
    for (const [lado, settings] of Object.entries(result.framing || {})) {
      for (const key of ['x','y','zoom']) {
        const value = inputs.framing?.[lado]?.[key] ?? settings[key]
        const [min,max] = key === 'zoom' ? [1,3] : [0,100]
        if (!Number.isFinite(value) || value < min || value > max) {
          throw Error('Invalid ' + key + ' framing: ' + lado + '. Expected values from ' + min + ' to ' + max + '.')
        }
        settings[key] = value
      }
    }
    validate(recipe,result)
    return result
  }

  window.nodeatlas = { render }
})()
