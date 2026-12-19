// The coherence kit's lacquer (net.wirenook.coherence, Shaders/Manifold.cginc) on an ordinary mesh: the avatar's
// manifolds, which turn through the hidden dimension by blendshapes and are coloured from the palette.
Shader "Wirenook/Bot/Manifold Lacquer"
{
    Properties
    {
        _MainTex ("Palette", 2D) = "white" {}
        _Warm ("Film: one end", Color) = (1, 0.84, 0.96, 1)
        _Cool ("Film: the other", Color) = (0.45, 0.96, 1, 1)
        // The thing that is being put down, drawn as a hologram (net.wirenook.assets, Hologram); 0 for none.
        _WirenookHologram ("Hologram", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "Queue" = "Geometry" }
        Cull Off

        Pass
        {
            Tags { "LightMode" = "ForwardBase" }
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            #include "UnityLightingCommon.cginc"

            // The finish, as net.wirenook.coherence's Shaders/Manifold.cginc has it (ManifoldGloss), which
            // this project does not install: lacquer over a film over glass, lit by the reflection probe.
            float3 ManifoldProbe(float3 d)
            {
                float4 probe = UNITY_SAMPLE_TEXCUBE_LOD(unity_SpecCube0, d, 0);
                return DecodeHDR(probe, unity_SpecCube0_HDR);
            }
            #define MANIFOLD_SKY(d) ManifoldProbe(d)

            float3 ManifoldGloss(float3 normal, float3 view, float3 light, float3 lightColour, float3 own, float3 warm, float3 cool)
            {
                float3 n = dot(normal, view) < 0 ? -normal : normal;
                float facing = saturate(dot(n, view));
                float edge = 1 - facing;
                float fresnel = 0.05 + 0.95 * edge * edge * edge * edge * edge;

                // Glass: what is behind, bent by a little more for each colour than for the last.
                float3 through = float3(MANIFOLD_SKY(refract(-view, n, 0.80)).r, MANIFOLD_SKY(refract(-view, n, 0.76)).g, MANIFOLD_SKY(refract(-view, n, 0.72)).b);
                float wrap = saturate(dot(n, light) * 0.5 + 0.5);
                float3 colour = own * (through * 0.5 + (0.25 + 0.75 * wrap * wrap) * lightColour * 0.5);

                // The film: thicker at the edge, so its colour runs.
                float film = 0.5 + 0.5 * cos(6.2831853 * (edge * 2.3 + n.y * 0.6));
                colour = lerp(colour, lerp(cool, warm, film) * (0.45 + 0.55 * wrap), 0.18 + 0.5 * edge);

                // Lacquer: the sky, and a studio that is not there: two long soft lamps, and the sun, twice.
                float3 bounce = reflect(-view, n);
                float3 mirror = MANIFOLD_SKY(bounce);
                float strip = smoothstep(0.10, 0.04, abs(bounce.y - 0.42)) * smoothstep(0.75, 0.55, abs(bounce.x));
                strip += smoothstep(0.05, 0.02, abs(bounce.x + 0.35)) * smoothstep(0.1, 0.3, bounce.y) * 0.7;
                float3 h = normalize(light + view);
                float shine = saturate(dot(n, h));
                float sun = pow(shine, 900) * 9 + pow(shine, 60) * 0.5;
                colour = lerp(colour, mirror, saturate(fresnel + 0.12)) + (strip * 0.8 + sun) * lerp(lightColour, 1, 0.5);
                return colour;
            }


            sampler2D _MainTex;
            float4 _MainTex_ST, _Warm, _Cool;
            float _WirenookHologram;

            struct appdata
            {
                float4 vertex : POSITION;
                float3 normal : NORMAL;
                float2 uv : TEXCOORD0;
                float2 tag : TEXCOORD1;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct v2f
            {
                float4 pos : SV_POSITION;
                float3 world : TEXCOORD0;
                float3 normal : TEXCOORD1;
                float2 uv : TEXCOORD2;
                nointerpolation float hologram : TEXCOORD3;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            v2f vert(appdata v)
            {
                v2f o;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.pos = UnityObjectToClipPos(v.vertex);
                o.world = mul(unity_ObjectToWorld, v.vertex).xyz;
                o.normal = UnityObjectToWorldNormal(v.normal);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex);
                // A vertex is tagged with its thing as (-thing, -2).
                o.hologram = _WirenookHologram > 0.5 && v.tag.y < -1.5 && abs(-v.tag.x - _WirenookHologram) < 0.5;
                return o;
            }

            fixed4 frag(v2f i) : SV_Target
            {
                float3 view = normalize(_WorldSpaceCameraPos - i.world);
                if (i.hologram > 0.5)
                {
                    // Climbing bands of light with nothing between them, brighter at the edges.
                    clip(frac(i.world.y * 45 - _Time.y * 0.6) - 0.45);
                    float rim = 1 - abs(dot(normalize(i.normal), view));
                    return fixed4(lerp(_Cool.rgb * 0.45, 1, rim * rim * 0.7), 1);
                }
                float3 light = dot(_WorldSpaceLightPos0.xyz, _WorldSpaceLightPos0.xyz) > 0.01 ? normalize(_WorldSpaceLightPos0.xyz) : float3(0.4, 0.8, -0.3);
                float3 own = tex2D(_MainTex, i.uv).rgb;
                return fixed4(ManifoldGloss(normalize(i.normal), view, light, max(_LightColor0.rgb, 0.4), own, _Warm.rgb, _Cool.rgb), 1);
            }
            ENDCG
        }
    }
    Fallback "Diffuse"
}
