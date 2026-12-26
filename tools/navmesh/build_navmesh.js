// Navigation meshes for zdoom-pathfinding (zscript/survival/lib/znav): models/nav/<MAP>.json, which the game loads with the
// map (SurvNav, zscript/survival/nav.zs); Jane (actors/npc/jane.zs) and our monsters (SurvPathChaser) follow paths on it.
//
//   node tools/navmesh/build_navmesh.js [MAP ...]          default: NAV_MAPS. Rerun after rebuilding the map.
//
// Needs Node.js and, once:  cd tools/navmesh/generator && npm ci
// tools/navmesh/generator is disasteroftheuniverse's zdoom-navmesh-generator (MIT, LICENSE there), its web app and server
// left out: this script calls its build steps directly. Steps:
//   1. the map in UZDoom with tools/navmesh/probe loaded beside the game (a scratch config, a small window, no sound): the
//      probe prints every solid actor's box and every blocking two-sided line once the props have spawned their blockers;
//      the generator itself only knows floors and one-sided walls, so without them desks, cubicle walls and glass walls
//      would be walkable;
//   2. the generator turns the map's TEXTMAP into floors and walls, those obstacles go in as tall boxes, Recast builds the
//      mesh (OPTIONS: in map units / 64, the generator's scale);
//      A map whose storeys are 3D floors (ATRIUM) can't be read off its sectors: its builder writes its solid parts as boxes
//      to tools/navmesh/<MAP>.boxes.json ({"boxes": [[x0, x1, y0, y1, z0, z1], ...]}), used in place of floors and walls;
//   3. its JSON goes to models/nav/<MAP>.json.
// UZDOOM / FREEDOOM_WAD env override the engine and IWAD paths.
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn } = require('child_process');

const ROOT = path.resolve(__dirname, '..', '..');
const GEN = path.join(__dirname, 'generator');
const NAV_MAPS = ['LOBBY', 'BASEMENT01', 'OFFICE', 'ATRIUM', 'RIFTLAB1', 'RIFTLAB2', 'RIFTLAB3', 'RIFTLAB4', 'RIFTBAS1', 'RIFTBAS2', 'RIFTBAS3', 'RIFTBAS4', 'RIFTOFF1', 'RIFTOFF2', 'RIFTOFF3', 'RIFTOFF4', 'RIFTSEC1', 'RIFTSEC2', 'RIFTSEC3', 'RIFTSEC4'];
const UZDOOM = process.env.UZDOOM || 'D:/UZDoom/uzdoom.exe';
const IWAD = process.env.FREEDOOM_WAD || 'D:/Freedoom/freedoom2.wad';
const PROBE_TIMEOUT = 120000;   // ms

const SCALE = 1 / 64;           // the generator's map scale
const AGENT_H = 60;            // Jane's height (our monsters' are about it)
const OPTIONS = {               // Recast, in map units * SCALE
	cellSize: 8 * SCALE,         // the maps' 8-unit cell grid
	cellHeight: 4 * SCALE,
	agentHeight: AGENT_H * SCALE,
	agentRadius: 16 * SCALE,
	agentMaxClimb: 24 * SCALE,   // MaxStepHeight
	agentMaxSlope: 40,
	regionMinSize: 8,            // cells across: smaller islands (inside a prop's box, on its top) are dropped
	regionMergeSize: 32,
	edgeMaxLen: 16,
	edgeMaxError: 1.3,
};
const CURVED_RADIUS = 24;       // for a map given as boxes: actors are square boxes, their corners reach further against slanting parapets
const WALL_H = 128;             // how tall a blocking line's wall and a prop's box stand over the floor (at least that)
const WALL_T = 2;               // a blocking line's wall thickness

if (!fs.existsSync(path.join(GEN, 'node_modules'))) {
	console.error('Run "npm ci" in tools/navmesh/generator first.');
	process.exit(1);
}
// recastjs's OBJ loader (its recastnavigation.patch, rcMeshLoaderObj::loadContents) deletes the buffer of the string it
// is given, which the string then frees a second time. Whether the allocator notices depends on the heap (OFFICE got
// through, LOBBY aborted). So recastjs is loaded here, before the generator asks for it, without that delete.
(function patchRecast() {
	const Module = require('module');
	const file = require.resolve('recastjs', { paths: [GEN] });
	const BAD = 'if ($contents) __ZdaPv($contents);';
	const src = fs.readFileSync(file, 'utf-8');
	if (src.split(BAD).length != 2) throw new Error('recastjs: the OBJ loader\'s delete is not where it was');
	const m = new Module(file, module);
	m.filename = file;
	m.paths = Module._nodeModulePaths(path.dirname(file));
	m._compile(src.replace(BAD, ''), file);
	m.loaded = true;
	require.cache[file] = m;
})();
const THREE = require(require.resolve('three', { paths: [GEN] }));      // the generator's own copy
const BufferUtils = require(path.join(GEN, 'src', 'three', 'BufferUtils'));
const WadLoader = require(path.join(GEN, 'src', 'lib', 'WadLoader'));
const UDMFParser = require(path.join(GEN, 'src', 'UDMF', 'UDMFparser'));
const UDMFtoTHREE = require(path.join(GEN, 'src', 'lib', 'UDMFtoTHREE'));
const NavMesher = require(path.join(GEN, 'src', 'lib', 'Navmesher'));
const { makeZoneJSON } = require(path.join(GEN, 'src', 'lib', 'NavJSON'));

// 1. what blocks walking, from the engine
function probe(map) {
	const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'navprobe-'));
	const args = ['-iwad', IWAD, '-file', ROOT, path.join(__dirname, 'probe'), '-config', path.join(tmp, 'probe.ini'),
		'-nosound', '-skill', '1', '+vid_fullscreen', '0', '+vid_scalemode', '0', '+win_w', '640', '+win_h', '400',
		'+map', map, '-stdout'];
	console.log(`${map}: probing in UZDoom...`);
	return new Promise((resolve, reject) => {
		const game = spawn(UZDOOM, args, { cwd: path.dirname(UZDOOM), stdio: ['ignore', 'pipe', 'ignore'] });
		let text = '';
		game.stdout.on('data', chunk => { text += chunk; });
		const started = Date.now();
		const timer = setInterval(() => {
			const done = text.includes('NAVPROBE END');
			if (!done && Date.now() - started < PROBE_TIMEOUT) return;
			clearInterval(timer);
			game.kill();
			if (!done) return reject(new Error(`${map}: the probe printed nothing in ${PROBE_TIMEOUT / 1000} s`));
			const solids = [], lines = [];
			for (const row of text.split(/\r?\n/)) {
				const w = row.trim().split(/\s+/);
				if (w[0] == 'NAVSOLID') solids.push({ x: +w[1], y: +w[2], z: +w[3], r: +w[4], h: +w[5], cls: w[6] });
				else if (w[0] == 'NAVLINE') lines.push({ x1: +w[1], y1: +w[2], x2: +w[3], y2: +w[4], z: +w[5] });
			}
			resolve({ solids, lines });
		}, 500);
		game.on('error', err => { clearInterval(timer); reject(err); });
	});
}

// a box in map space (x, y on the map, z up), as the generator's geometry: (x, z, -y), positions only
function box(cx, cy, z0, w, d, h, turn = 0) {
	const g = new THREE.BoxGeometry(w, h, d).toNonIndexed();
	g.deleteAttribute('normal');
	g.deleteAttribute('uv');
	g.rotateY(turn);
	g.translate(cx, z0 + h / 2, -cy);
	return g;
}

function obstacles({ solids, lines }) {
	const parts = [];
	for (const s of solids) parts.push(box(s.x, s.y, s.z, 2 * s.r, 2 * s.r, Math.max(s.h, WALL_H)));
	for (const l of lines) {
		const dx = l.x2 - l.x1, dy = l.y2 - l.y1, len = Math.hypot(dx, dy);
		if (len < 1) continue;
		// BoxGeometry's width runs along x; rotateY turns x toward -z, the map's -y, so the map angle is the turn
		parts.push(box((l.x1 + l.x2) / 2, (l.y1 + l.y2) / 2, l.z, len + WALL_T, WALL_T, WALL_H, Math.atan2(dy, dx)));
	}
	return parts;
}

// Sectors nobody walks in are left out (user_nocast, the generator's own field): those under a sky ceiling (a map's 3D
// skybox room, the strip behind OFFICE's windows) and those lower than an agent (LOBBY's crouch-high vent duct: the
// generator knows no ceilings, so it would route through it).
function unwalked(textmap) {
	return textmap.replace(/sector\s*\{[^}]*\}/g, block => {
		const num = key => { const m = block.match(new RegExp('\\b' + key + '\\s*=\\s*(-?[\\d.]+)', 'i')); return m ? +m[1] : 0; };
		const sky = /textureceiling\s*=\s*"F_SKY1"/i.test(block);
		const low = num('heightceiling') - num('heightfloor') < AGENT_H;
		return sky || low ? block.replace(/\}$/, 'user_nocast = true;\n}') : block;
	});
}

async function navmesh(map) {
	const found = await probe(map);
	console.log(`${map}: ${found.solids.length} solid actors, ${found.lines.length} blocking lines`);
	const wad = await WadLoader.loadWAD(path.join(ROOT, 'maps', `${map}.wad`));
	const scene = UDMFtoTHREE.makeScene(await UDMFParser.parse(unwalked(await WadLoader.getTextMap(wad)))).navScene;
	const root = scene.children[0];             // the generator's map object, scaled by SCALE
	const parts = obstacles(found);
	const solid = path.join(__dirname, `${map}.boxes.json`);
	const options = { ...OPTIONS };
	if (fs.existsSync(solid)) {
		options.agentRadius = CURVED_RADIUS * SCALE;
		root.clear();
		for (const [x0, x1, y0, y1, z0, z1] of JSON.parse(fs.readFileSync(solid, 'utf-8')).boxes)
			parts.push(box((x0 + x1) / 2, (y0 + y1) / 2, z0, x1 - x0, y1 - y0, z1 - z0));
	}
	const geometry = BufferUtils.mergeBufferGeometries(parts);
	root.add(new THREE.Mesh(geometry, new THREE.MeshBasicMaterial()));
	scene.updateMatrixWorld(true);
	const config = { options, triangulation: 'earcut', merge_distance: 1.0, solo: true };
	const obj = UDMFtoTHREE.getOBJ(scene);
	if (process.env.NAV_OBJ) fs.writeFileSync(path.join(process.env.NAV_OBJ, `${map}.obj`), obj);
	const polys = await NavMesher.BuildRecastFromOBJ(obj, config);
	const { mesh, alt } = NavMesher.CreateSceneFromRecast(polys, config, scene);
	const data = makeZoneJSON(mesh, alt);
	const out = path.join(ROOT, 'models', 'nav', `${map}.json`);
	fs.mkdirSync(path.dirname(out), { recursive: true });
	fs.writeFileSync(out, JSON.stringify(data), { encoding: 'utf-8' });
	console.log(`${map}: ${data.nodes.length} nodes in ${data.groups} groups -> ${path.relative(ROOT, out)}`);
}

(async () => {
	const maps = process.argv.slice(2).map(m => m.toUpperCase());
	for (const map of maps.length ? maps : NAV_MAPS) await navmesh(map);
	process.exit(0);
})().catch(err => { console.error(err); process.exit(1); });
