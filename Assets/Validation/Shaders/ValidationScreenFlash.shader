// A stand-in for the screen-space shaders avatars put up: a fullscreen
// overlay of garish stripes, drawn the usual way (Overlay queue, no depth
// test, every vertex placed in clip space). For pictures of what the
// effect blocker covers; never shipped.
Shader "Hidden/Wirenook Validation/Screen Flash"
{
    Properties
    {
        _Opacity ("Opacity", Range(0, 1)) = 0.6
    }

    SubShader
    {
        Tags { "Queue" = "Overlay" "RenderType" = "Transparent" "IgnoreProjector" = "True" "DisableBatching" = "True" }
        Cull Off
        ZWrite Off
        ZTest Always
        Blend SrcAlpha OneMinusSrcAlpha

        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            float _Opacity;

            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; };

            v2f vert(appdata v)
            {
                v2f o;
                o.pos = float4(v.uv * 2.0 - 1.0, 0.5, 1.0);
                o.uv = v.uv;
                return o;
            }

            fixed4 frag(v2f i) : SV_Target
            {
                float band = frac((i.uv.x + i.uv.y) * 6.0);
                float3 colour = band < 0.33 ? float3(1, 0, 1) : band < 0.66 ? float3(0, 1, 0.2) : float3(1, 1, 0);
                return fixed4(colour, _Opacity);
            }
            ENDCG
        }
    }
}
