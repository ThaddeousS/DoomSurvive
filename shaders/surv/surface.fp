// shaders/surv/surface.fp: the game's surface material shader (GLDEFS `shader` on every material
// make_models.py and make_materials.py write). On top of the engine's specular light model:
//  - depth: a small parallax offset (height = the texel's brightness, like the normal maps) and
//    cavity darkening (a texel darker than its blurred surroundings is a groove, a seam, a crack);
//  - roughness / AO maps: AO darkens seams, grooves and panel gaps; glossiness follows roughness
//    (polished spots tight, matte broad) and the roughest faces (concrete) get exaggerated relief;
//  - specular response: the specular map scales the shine per texel, a Fresnel term brightens
//    grazing angles, so the normal-mapped surface catches each dynamic light unevenly;
//  - contact shadow: walls darken toward the floor and the ceiling they meet. The engine computes
//    the distance to both planes (glowdist) only for sectors with a glow, so SurvDayNight.SeamGlow
//    (daynight.zs) gives every sector a near-black one. That glow is also how this shader tells
//    map geometry from models: models never get glow parameters.
// Every material using it must name `texture roughmap` and `texture aomap` (the samplers are
// declared from those lines): make_mesh_maps.py / make_materials.py write them.
// Paths under shaders/glsl/ and shaders/pp/ are the engine's: keep ours in shaders/surv/.

const float SURV_DEPTH_WALL = 5.0;		// parallax, in texels at a 45 degree view, map textures
const float SURV_DEPTH_MODEL = 1.0;		// the same, model skins (atlas patches: keep inside them)
const float SURV_CAVITY = 1.6;			// cavity darkening strength
const float SURV_SPEC_BOOST = 1.6;		// overall specular level x
const float SURV_FRESNEL = 2.5;			// extra specular at grazing angles
const float SURV_AO_POW = 1.4;			// AO map contrast
const float SURV_ROUGH_RELIEF = 1.2;	// extra normal-map relief on the roughest faces (x 1 + this)
const float SURV_ROUGH_FROM = 0.7;		// roughness where that starts
const float SURV_GLOSS_SMOOTH = 2.2;	// glossiness x at roughness 0
const float SURV_GLOSS_ROUGH = 0.3;		// and at roughness 1
const float SURV_SEAM_FLOOR = 48.0;		// wall darkening reaches this far up from the floor (map units)
const float SURV_SEAM_CEIL = 28.0;		// and down from the ceiling
const float SURV_SEAM_DARK = 0.4;		// light left right at the corner

float SurvLum(vec3 c)
{
	return dot(c, vec3(0.299, 0.587, 0.114));
}

// tangent frame from screen-space derivatives (the engine's cotangent_frame, normalised)
mat3 SurvFrame(vec3 n, vec3 p, vec2 uv)
{
	vec3 dp1 = dFdx(p);
	vec3 dp2 = dFdy(p);
	vec2 duv1 = dFdx(uv);
	vec2 duv2 = dFdy(uv);
	vec3 dp2perp = cross(n, dp2);
	vec3 dp1perp = cross(dp1, n);
	vec3 t = dp2perp * duv1.x + dp1perp * duv2.x;
	vec3 b = dp2perp * duv1.y + dp1perp * duv2.y;
	return mat3(normalize(t + vec3(1e-7)), normalize(b + vec3(1e-7)), n);
}

void SetupMaterial(inout Material material)
{
	bool level = uGlowTopColor.a > 0.0 || uGlowBottomColor.a > 0.0;
	vec3 n = normalize(vWorldNormal.xyz);
	vec3 v = normalize(uCameraPos.xyz - pixelpos.xyz);
	vec2 uv = vTexCoord.st;
	vec2 texels = vec2(textureSize(tex, 0));

	// parallax: shift the lookup toward the viewer where the surface is high (bright)
	mat3 tbn = SurvFrame(n, pixelpos.xyz, uv);
	vec3 vt = vec3(dot(v, tbn[0]), dot(v, tbn[1]), dot(v, n));
	float h = SurvLum(texture(tex, uv).rgb);
	float depth = level ? SURV_DEPTH_WALL : SURV_DEPTH_MODEL;
	uv += vt.xy / max(vt.z, 0.35) * (h - 0.5) * depth / texels;

	SetMaterialProps(material, uv);

	// the material's roughness and AO maps (texture roughmap / aomap in its GLDEFS block)
	float rough = texture(roughmap, uv).r;
	float ao = pow(texture(aomap, uv).r, SURV_AO_POW);

	// rough faces (concrete, stone, asphalt) get their normal-map relief exaggerated
	float relief = 1.0 + SURV_ROUGH_RELIEF * smoothstep(SURV_ROUGH_FROM, 1.0, rough);
	material.Normal = normalize(n + (material.Normal - n) * relief);

	// cavity: darker than the blurred neighbourhood = recessed; with the AO map, seams and grooves
	float lod = level ? 3.0 : 2.0;
	float here = SurvLum(material.Base.rgb);
	float around = SurvLum(textureLod(tex, uv, lod).rgb);
	float cavity = clamp(1.0 + (here - around) * SURV_CAVITY, 0.7, 1.08) * ao;
	material.Base.rgb *= cavity;

	// specular: the map's strength, glossiness from roughness (polished tight, matte broad),
	// Fresnel at grazing angles; occluded texels shine less
	vec3 spec = texture(speculartexture, uv).rgb;
	float fresnel = 1.0 + SURV_FRESNEL * pow(1.0 - clamp(dot(n, v), 0.0, 1.0), 5.0);
	material.Specular = spec * cavity;
	material.Glossiness = uSpecularMaterial.x * mix(SURV_GLOSS_SMOOTH, SURV_GLOSS_ROUGH, rough);
	material.SpecularLevel = uSpecularMaterial.y * SURV_SPEC_BOOST * fresnel;

	// contact shadow where walls meet floors and ceilings (walls only: flats lie in those planes)
	if (level && abs(n.y) < 0.5)
	{
		float shade = 1.0;
		if (uGlowBottomColor.a > 0.0)
			shade *= mix(SURV_SEAM_DARK, 1.0, smoothstep(0.0, SURV_SEAM_FLOOR, glowdist.y));
		if (uGlowTopColor.a > 0.0)
			shade *= mix(SURV_SEAM_DARK, 1.0, smoothstep(0.0, SURV_SEAM_CEIL, glowdist.x));
		material.Base.rgb *= shade;
		material.Specular *= shade;
	}
}
