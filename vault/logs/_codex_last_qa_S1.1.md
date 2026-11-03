**《Codex CLI (gpt-6.1-sol) 实机架构与安全锁复核报告》**

只读静审，未实机验证。

① EventBus类型、契约齐；DataManager:37未验JSON字段类型、44行袋容量非固定4；draft:114参数无界，可重复/缺项。

② Shader推断兼容WebGL2，但覆盖COLOR丢失modulate；4.7.2待实测（[官方说明](https://docs.godotengine.org/en/stable/tutorials/shaders/shader_reference/canvas_item_shader.html#color-and-texture)）。

建议：

1. S1.2：池≤150，溢出守恒合并伤害，独立于熔炼1.8锁。
2. S1.3：迭代回绕设步数预算、深度≤3，最终回气≥0.2s。