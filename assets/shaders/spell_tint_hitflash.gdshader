// @MODULE: spell_tint_hitflash.gdshader (256x256 灰度像素母图集双色染色 + 受击闪白 + 灵光护目半透明着色器)
// @AUTHOR: 07-Art (视觉美术总管)
// @COMPATIBILITY: Godot 4.7 gl_compatibility (WebGL 2.0 / 微信小游戏 100% 兼容)
shader_type canvas_item;

// 内芯主色（如 TRIGGER 紫金 #C084FC 或 PROJECTILE 赤红 #F87171）
uniform vec4 primary_color : source_color = vec4(0.973, 0.443, 0.443, 1.0);
// 外焰/道纹次色（八卦炉二合一复合神通或 MODIFIER 附魔色，如翠绿 #4ADE80 / 青蓝 #38BDF8）
uniform vec4 secondary_color : source_color = vec4(0.753, 0.518, 0.988, 1.0);
// 是否启用双色复合渐变（0.0 = 单色染色，1.0 = 八卦炉合成神通内外双色流光）
uniform float dual_tone_mix : hint_range(0.0, 1.0) = 0.35;
// 妖兽/主角受击瞬间闪白强度（0.0 = 正常，1.0 = 纯白受击反馈）
uniform float hit_flash : hint_range(0.0, 1.0) = 0.0;
// 灵光护目（特效透明度调节开关：默认 1.0，开启护目模式时降至 0.50 防光污染遮挡走位）
uniform float vfx_opacity : hint_range(0.15, 1.0) = 1.0;

void fragment() {
	vec4 vertex_col = COLOR;
	vec4 tex = texture(TEXTURE, UV);
	// 提取灰度像素母图集的明度值 (Luminance)
	float lum = dot(tex.rgb, vec3(0.299, 0.587, 0.114));

	// 高亮内芯映射至 primary_color，暗部外焰映射至 secondary_color
	vec3 dual_tinted = mix(secondary_color.rgb * 0.85, primary_color.rgb * 1.25, smoothstep(0.25, 0.85, lum));
	vec3 single_tinted = primary_color.rgb * (0.4 + lum * 0.85);
	vec3 final_rgb = mix(single_tinted, dual_tinted, dual_tone_mix) * vertex_col.rgb;

	// 叠加受击闪白效果
	final_rgb = mix(final_rgb, vec3(1.0, 1.0, 1.0), hit_flash);

	COLOR = vec4(final_rgb, tex.a * primary_color.a * vertex_col.a * vfx_opacity);
}
