// Genera presets/flag-motion.js. Ejecutar con Node desde cualquier carpeta.
// El solucionador y las fuerzas de FlagWaver se usan bajo MIT (flagwaver.LICENSE).
import { writeFileSync } from 'node:fs';
import { BufferGeometry, Float32BufferAttribute, Object3D, StreamDrawUsage, Vector3 } from '../vendor/three.module.js';

const ITERATION_COUNT = 2;
const DRAG = 0.97;
const DRAG_COEFFICIENT = 0.12;
const AIR_DENSITY = 1.225;
const G = 9.80665;

/**
 * Parametric Surfaces Geometry
 * based on the brilliant article by @prideout https://prideout.net/blog/old/blog/index.html@p=44.html
 */

class ParametricGeometry extends BufferGeometry {

	constructor( func = ( u, v, target ) => target.set( u, v, Math.cos( u ) * Math.sin( v ) ), slices = 8, stacks = 8 ) {

		super();

		this.type = 'ParametricGeometry';

		this.parameters = {
			func: func,
			slices: slices,
			stacks: stacks
		};

		// buffers

		const indices = [];
		const vertices = [];
		const normals = [];
		const uvs = [];

		const EPS = 0.00001;

		const normal = new Vector3();

		const p0 = new Vector3(), p1 = new Vector3();
		const pu = new Vector3(), pv = new Vector3();

		// generate vertices, normals and uvs

		const sliceCount = slices + 1;

		for ( let i = 0; i <= stacks; i ++ ) {

			const v = i / stacks;

			for ( let j = 0; j <= slices; j ++ ) {

				const u = j / slices;

				// vertex

				func( u, v, p0 );
				vertices.push( p0.x, p0.y, p0.z );

				// normal

				// approximate tangent vectors via finite differences

				if ( u - EPS >= 0 ) {

					func( u - EPS, v, p1 );
					pu.subVectors( p0, p1 );

				} else {

					func( u + EPS, v, p1 );
					pu.subVectors( p1, p0 );

				}

				if ( v - EPS >= 0 ) {

					func( u, v - EPS, p1 );
					pv.subVectors( p0, p1 );

				} else {

					func( u, v + EPS, p1 );
					pv.subVectors( p1, p0 );

				}

				// cross product of tangent vectors returns surface normal

				normal.crossVectors( pu, pv ).normalize();
				normals.push( normal.x, normal.y, normal.z );

				// uv

				uvs.push( u, v );

			}

		}

		// generate indices

		for ( let i = 0; i < stacks; i ++ ) {

			for ( let j = 0; j < slices; j ++ ) {

				const a = i * sliceCount + j;
				const b = i * sliceCount + j + 1;
				const c = ( i + 1 ) * sliceCount + j + 1;
				const d = ( i + 1 ) * sliceCount + j;

				// faces one and two

				indices.push( a, b, d );
				indices.push( b, c, d );

			}

		}

		// build geometry

		this.setIndex( indices );
		this.setAttribute( 'position', new Float32BufferAttribute( vertices, 3 ) );
		this.setAttribute( 'normal', new Float32BufferAttribute( normals, 3 ) );
		this.setAttribute( 'uv', new Float32BufferAttribute( uvs, 2 ) );

	}

}



// FlagWaver · physics/Particle
/**
 * @class Particle
 *
 * @classdesc Represents a mass in a mass-spring system.
 *
 * @param {THREE.Vector3} position
 * @param {number} mass
 */
class Particle {
    constructor(position, mass) {
        this.position           = position.clone();
        this.previous           = position.clone();
        this.original           = position.clone();
        this.mass               = mass;
        this.inverseMass        = 1 / mass;
        this.acceleration       = new Vector3();
        this.tmp                = new Vector3();
    }

    // Apply force
    applyForce(force) {
        this.acceleration.addScaledVector(force, this.inverseMass);
    }

    // Compute new position
    integrate(deltaTimeSq) {
        // Perform verlet integration
        const tmp = this.tmp
            .subVectors(this.position, this.previous)
            .multiplyScalar(DRAG)
            .add(this.position)
            .addScaledVector(this.acceleration, deltaTimeSq);

        this.tmp                = this.previous;
        this.previous           = this.position;
        this.position           = tmp;

        this.acceleration.set(0, 0, 0);
    }
}


// FlagWaver · physics/Constraint
const diff = new Vector3();

/**
 * @class Constraint
 *
 * @classdesc Represents a spring constraint in a mass-spring system.
 *
 * @param {Particle} p1
 * @param {Particle} p2
 * @param {number} restDistance
 */
class Constraint {
    constructor(p1, p2, restDistance) {
        this.p1 = p1;
        this.p2 = p2;
        this.restDistance = restDistance;
    }

    resolve() {
        const p1 = this.p1;
        const p2 = this.p2;
        const restDistance = this.restDistance;

        diff.subVectors(p2.position, p1.position);

        const currentDistance = diff.length();

        if (currentDistance === 0) { return; } // Prevents division by 0

        const correction = diff.multiplyScalar(
            (1 - restDistance / currentDistance) / 2
        );

        p1.position.add(correction);
        p2.position.sub(correction);
    }
}


// FlagWaver · physics/Cloth
/**
 * @class Cloth
 *
 * @classdesc Simulates the physics of a rectangular cloth using
 * a mass-spring system.
 *
 * @param {number} xSegments - Number of nodes along the x-axis
 * @param {number} ySegments - Number of nodes along the y-axis
 * @param {number} restDistance - Rest distance between adjacent nodes
 * @param {number} mass - Mass of the cloth material
 */
class Cloth {
    constructor(xSegments, ySegments, restDistance, mass) {
        // Cloth properties
        const width = restDistance * xSegments;
        const height = restDistance * ySegments;

        const particles = [];
        const constraints = [];

        // Get particle at position (u, v)
        const particleAt = (u, v) => particles[u + v * (xSegments + 1)];

        // Cloth plane function
        const plane = (u, v, target) => {
            target.set(u * width, v * height, 0);
        };

        //
        // Particles
        //

        const position = new Vector3();
        const particleMass = mass / ((ySegments + 1) * (xSegments + 1));

        for (let v = 0; v <= ySegments; v++) {
            for (let u = 0; u <= xSegments; u++) {
                plane(u / xSegments, v / ySegments, position);

                particles.push(new Particle(position, particleMass));
            }
        }

        //
        // Constraints
        //

        // Structural constraints

        for (let v = 0; v < ySegments; v++) {
            for (let u = 0; u < xSegments; u++) {
                constraints.push(new Constraint(
                    particleAt(u, v),
                    particleAt(u, v + 1),
                    restDistance
                ));

                constraints.push(new Constraint(
                    particleAt(u, v),
                    particleAt(u + 1, v),
                    restDistance
                ));
            }
        }

        for (let u = xSegments, v = 0; v < ySegments; v++) {
            constraints.push(new Constraint(
                particleAt(u, v),
                particleAt(u, v + 1),
                restDistance
            ));
        }

        for (let v = ySegments, u = 0; u < xSegments; u++) {
            constraints.push(new Constraint(
                particleAt(u, v),
                particleAt(u + 1, v),
                restDistance
            ));
        }

        // Geometry
        //

        const geometry = new ParametricGeometry(plane, xSegments, ySegments);

        geometry.getAttribute('position').setUsage(StreamDrawUsage);

        // Public properties and methods
        this.xSegments          = xSegments;
        this.ySegments          = ySegments;
        this.restDistance       = restDistance;
        this.width              = width;
        this.height             = height;
        this.particles          = particles;
        this.constraints        = constraints;
        this.particleAt         = particleAt;
        this.geometry           = geometry;
    }

    reset() {
        const particles = this.particles;

        for (let i = 0, ii = particles.length; i < ii; i++) {
            const particle = particles[i];

            particle.previous.copy(
                particle.position.copy(
                    particle.original
                )
            );
        }
    }

    simulate(deltaTime) {
        const particles = this.particles;
        const constraints = this.constraints;
        const deltaTimeSq = deltaTime * deltaTime;

        // Compute new particle positions
        for (let i = 0, ii = particles.length; i < ii; i++) {
            particles[i].integrate(deltaTimeSq);
        }

        // Resolve constraints
        for (let n = 0, nn = ITERATION_COUNT; n < nn; n++) {
            for (let i = 0, ii = constraints.length; i < ii; i++) {
                constraints[i].resolve();
            }
        }
    }

    render() {
        const particles = this.particles;
        const geometry = this.geometry;
        const positionAttribute = geometry.getAttribute('position');
        const positions = positionAttribute.array;

        for (let i = 0, ii = particles.length; i < ii; i++) {
            const position = particles[i].position;
            const j = i * 3;

            positions[j]        = position.x;
            positions[j + 1]    = position.y;
            positions[j + 2]    = position.z;
        }

        positionAttribute.needsUpdate = true;

        geometry.computeVertexNormals();
    }
}


// FlagWaver · interactions/utils/localizeForce
const tmp = new Vector3();
const worldPosition = new Vector3();

/**
 * @function localizeForce
 *
 * @description Transforms a force vector from global space to local space.
 *
 * @param {THREE.Vector3} force - Vector representing a force
 * @param {THREE.Object3D} [object] - Local object
 */
function localizeForce(force, object) {
    /*
     * Converts the direction and magnitude of a given vector from
     * world coordinate space to the local space of the given object.
     * The given vector is expected to represent direction and magnitude
     * only, it does not represent a position in 3D space.
     */

    tmp.copy(force);

    if (object instanceof Object3D) {
        // Discard world position information
        worldPosition.setFromMatrixPosition(object.matrixWorld);
        tmp.add(worldPosition);

        object.worldToLocal(tmp);
    }

    return tmp;
}


// FlagWaver · interactions/applyGravityToCloth
const gravity = new Vector3(0, -G, 0);

/**
 * @function applyGravityToCloth
 *
 * @description Applies downward gravity force to cloth.
 *
 * @param {Cloth} cloth
 * @param {THREE.Object3D} [object]
 */
function applyGravityToCloth(cloth, object) {
    const particles = cloth.particles;
    const force = localizeForce(gravity, object);

    for (let i = 0, ii = particles.length; i < ii; i++) {
        particles[i].acceleration.add(force);
    }
}


// FlagWaver · interactions/applyWindForceToCloth
const cb = new Vector3();
const ab = new Vector3();

function computeFaceNormal(vA, vB, vC) {
    cb.subVectors(vC, vB);
    ab.subVectors(vA, vB);
    cb.cross(ab);
    cb.normalize();

    return cb;
}

/**
 * @function applyWindForceToCloth
 *
 * @description Applies wind force to cloth.
 *
 * @param {Cloth} cloth
 * @param {Wind} wind
 * @param {THREE.Object3D} [object]
 */
function applyWindForceToCloth(cloth, wind, object) {
    const particles = cloth.particles;
    const index = cloth.geometry.getIndex();

    if (wind) {
        const faceArea = cloth.restDistance * cloth.restDistance / 2;

        const force = localizeForce(wind.pressure, object)
            .multiplyScalar(DRAG_COEFFICIENT * faceArea / 3);

        for (let i = 0, ii = index.count; i < ii; i += 3) {
            const a = index.getX(i);
            const b = index.getX(i + 1);
            const c = index.getX(i + 2);

            const particleA = particles[a];
            const particleB = particles[b];
            const particleC = particles[c];

            const projectedForce = computeFaceNormal(
                particleA.position,
                particleB.position,
                particleC.position
            );

            projectedForce.multiplyScalar(projectedForce.dot(force));

            particleA.applyForce(projectedForce);
            particleB.applyForce(projectedForce);
            particleC.applyForce(projectedForce);
        }
    }
}


// Se simula una sola vez por velocidad. Los datos guardan desplazamientos de
// la malla plana, normalizados por el ancho y el alto de referencia.
const xSegments = 20, ySegments = 10, unit = 0.105;
const frames = 64, overlap = 16, sampleStep = 4, stepsPerSecond = 60;
const fps = stepsPerSecond / sampleStep, firstWind = 5, lastWind = 10;
const quantization = 12000;
const windField = { pressure: new Vector3() };

function record(wind) {
  const width = xSegments * unit, height = ySegments * unit;
  const cloth = new Cloth(xSegments, ySegments, unit, width * height * 0.11);
  const pins = Array.from({ length: ySegments + 1 }, (_, row) => cloth.particleAt(0, row));
  const lift = G * (0.61 - 0.025 * (wind - firstWind));
  const samples = [];

  for (let step = 0; step < 180 + (frames + overlap) * sampleStep; step++) {
    const t = step / stepsPerSecond;
    const speed = Math.min(lastWind, Math.max(firstWind, wind * (1 + 0.065 * Math.sin(t * 1.3))));
    windField.pressure.set(2, 0.02 * Math.cos(t), 0.96 + 0.18 * Math.sin(t * 2.1))
      .normalize().multiplyScalar(0.5 * AIR_DENSITY * speed ** 2);
    applyGravityToCloth(cloth);
    for (const particle of cloth.particles) particle.acceleration.y += lift;
    applyWindForceToCloth(cloth, windField);
    cloth.simulate(1 / stepsPerSecond);
    for (let pass = 0; pass < 4; pass++) {
      for (const constraint of cloth.constraints) constraint.resolve();
      for (const p of pins) p.position.copy(p.original);
    }
    for (const p of pins) p.previous.copy(p.original);

    if (step < 180 || step % sampleStep !== 0) continue;
    const values = [];
    // PlaneGeometry de Three.js almacena las filas de arriba abajo.
    for (let row = ySegments; row >= 0; row--) {
      for (let col = 0; col <= xSegments; col++) {
        const { position, original } = cloth.particleAt(col, row);
        values.push((position.x - original.x) / width, (position.y - original.y) / height, position.z / width);
      }
    }
    samples.push(values);
  }

  // Une el final con el comienzo durante el solape. La primera muestra del
  // ciclo es la continuación natural de la última.
  return samples.slice(0, frames).flatMap((sample, i) => {
    if (i >= overlap) return sample;
    const p = i / overlap;
    const smooth = p * p * (3 - 2 * p);
    return sample.map((v, j) => samples[frames + i][j] * (1 - smooth) + v * smooth);
  });
}

const data = [];
for (let wind = firstWind; wind <= lastWind; wind++) data.push(...record(wind));
const packed = Buffer.alloc(data.length * 2);
for (let i = 0; i < data.length; i++) packed.writeInt16LE(Math.round(data[i] * quantization), i * 2);
const header = '// Generado por tools/bake_flag_motion.mjs; movimiento precalculado a partir de FlagWaver (MIT).\n';
const meta = { xSegments, ySegments, frames, fps, firstWind, lastWind, quantization };
writeFileSync(new URL('../presets/flag-motion.js', import.meta.url),
  header + 'export const meta = ' + JSON.stringify(meta) + ';\n' +
  'export const packed =\n' + packed.toString('base64').match(/.{1,160}/g).map(s => JSON.stringify(s)).join(' +\n') + ';\n');
