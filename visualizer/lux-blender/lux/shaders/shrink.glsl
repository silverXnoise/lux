// Half the size: the average of each four pixels.
out vec4 colour;
uniform sampler2D light;
void main() { colour = texture(light, uv); }
