using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// Builds the whole "Christmas Snow House" experience at runtime so the project
/// has no binary scene dependencies and runs the same on PICO and Meta Quest 3
/// through OpenXR.
/// </summary>
public class ChristmasWorld : MonoBehaviour
{
    public Camera EyeCamera { get; private set; }
    public HudController Hud { get; private set; }

    private static readonly Color Red = new Color(0.86f, 0.16f, 0.20f);
    private static readonly Color Gold = new Color(1f, 0.78f, 0.24f);
    private static readonly Color Blue = new Color(0.24f, 0.52f, 0.92f);
    private static readonly Color Pink = new Color(0.95f, 0.44f, 0.62f);
    private static readonly Color Purple = new Color(0.55f, 0.38f, 0.85f);
    private static readonly Color Green = new Color(0.22f, 0.70f, 0.44f);
    private static readonly Color Ribbon = new Color(0.99f, 0.95f, 0.78f);

    private static readonly string[] Wishes =
    {
        "愿你今年的每个愿望，都准时送达。",
        "圣诞快乐！明年也要一起把想法做成作品。",
        "把加班的疲惫留在今年，把好运带进新的一年。",
        "有人惦记你，就是最好的圣诞礼物。",
        "雪落无声，愿你所愿皆成。",
        "拆开这一盒，是一整年的好心情。",
    };

    private static readonly float[] GiftAngles = { 20f, 117f, 203f, 272f, 321f, 66f };

    private Font _font;

    private void Awake()
    {
        _font = CreateFont();
        BuildLighting();
        BuildRig();
        BuildGround();
        BuildTree();
        BuildGifts();
        BuildSnow();
        BuildHud();
        BuildSidePanels();

        var gaze = gameObject.AddComponent<GazeInteractor>();
        gaze.Initialize(EyeCamera, Hud);
    }

    private static Font CreateFont()
    {
        Font font = Font.CreateDynamicFontFromOSFont(
            new[] { "Noto Sans CJK SC", "Noto Sans SC", "Source Han Sans SC", "PingFang SC", "Microsoft YaHei", "sans-serif" },
            32);
        if (font == null)
        {
            font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
        }
        return font;
    }

    private void BuildLighting()
    {
        var lightObject = new GameObject("KeyLight");
        var light = lightObject.AddComponent<Light>();
        light.type = LightType.Directional;
        light.intensity = 1.15f;
        light.color = new Color(1f, 0.96f, 0.90f);
        lightObject.transform.rotation = Quaternion.Euler(48f, -28f, 0f);

        var warmObject = new GameObject("TreeGlow");
        var warm = warmObject.AddComponent<Light>();
        warm.type = LightType.Point;
        warm.intensity = 2.4f;
        warm.range = 3.2f;
        warm.color = new Color(1f, 0.72f, 0.38f);
        warmObject.transform.position = new Vector3(0f, 1.15f, 1.65f);

        RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
        RenderSettings.ambientLight = new Color(0.34f, 0.40f, 0.52f);
        RenderSettings.fog = false;
    }

    private void BuildRig()
    {
        var rig = new GameObject("XR Rig");
        var cameraObject = new GameObject("Eye Camera");
        cameraObject.transform.SetParent(rig.transform, false);
        cameraObject.tag = "MainCamera";

        var camera = cameraObject.AddComponent<Camera>();
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(0.035f, 0.055f, 0.095f);
        camera.nearClipPlane = 0.05f;
        camera.farClipPlane = 60f;

        cameraObject.AddComponent<AudioListener>();
        cameraObject.AddComponent<XRCameraRig>();
        EyeCamera = camera;
    }

    private void BuildGround()
    {
        var ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
        ground.name = "Snow Ground";
        ground.transform.localScale = new Vector3(6f, 1f, 6f);
        ground.transform.position = Vector3.zero;
        SetColor(ground, new Color(0.93f, 0.96f, 1f));

        var skirt = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
        skirt.name = "Snow Skirt";
        skirt.transform.localScale = new Vector3(1.15f, 0.05f, 1.15f);
        skirt.transform.position = new Vector3(0f, -0.02f, 1.7f);
        SetColor(skirt, new Color(0.72f, 0.82f, 0.94f));
    }

    private void BuildTree()
    {
        var tree = new GameObject("Christmas Tree");
        tree.transform.position = new Vector3(0f, 0f, 1.7f);

        var trunk = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
        trunk.name = "Trunk";
        trunk.transform.SetParent(tree.transform, false);
        trunk.transform.localScale = new Vector3(0.10f, 0.14f, 0.10f);
        trunk.transform.localPosition = new Vector3(0f, 0.14f, 0f);
        SetColor(trunk, new Color(0.42f, 0.27f, 0.16f));

        var tierColors = new[]
        {
            new Color(0.10f, 0.38f, 0.24f),
            new Color(0.12f, 0.46f, 0.28f),
            new Color(0.14f, 0.54f, 0.32f),
            new Color(0.17f, 0.62f, 0.36f),
        };
        var tierRadii = new[] { 0.58f, 0.47f, 0.36f, 0.26f };
        var tierHeights = new[] { 0.52f, 0.48f, 0.44f, 0.40f };
        var tierCenters = new[] { 0.50f, 0.84f, 1.14f, 1.40f };

        for (int i = 0; i < tierRadii.Length; i++)
        {
            var tier = new GameObject("Tier " + (i + 1));
            tier.transform.SetParent(tree.transform, false);
            tier.transform.localPosition = new Vector3(0f, tierCenters[i], 0f);
            var filter = tier.AddComponent<MeshFilter>();
            filter.sharedMesh = CreateConeMesh(tierRadii[i], tierHeights[i], 28);
            var renderer = tier.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = CreateMaterial(tierColors[i]);
        }

        var ornamentColors = new[] { Red, Gold, Blue, Pink };
        var sphereMesh = GetSphereMesh();

        for (int tier = 0; tier < tierRadii.Length; tier++)
        {
            for (int i = 0; i < ornamentColors.Length; i++)
            {
                var ornament = new GameObject("Ornament");
                ornament.transform.SetParent(tree.transform, false);
                float angle = i * 90f + tier * 33f;
                float radius = tierRadii[tier] * 0.68f;
                float rad = angle * Mathf.Deg2Rad;
                ornament.transform.localPosition = new Vector3(
                    Mathf.Cos(rad) * radius,
                    tierCenters[tier] - tierHeights[tier] * 0.2f,
                    Mathf.Sin(rad) * radius);
                ornament.transform.localScale = Vector3.one * 0.075f;
                var filter = ornament.AddComponent<MeshFilter>();
                filter.sharedMesh = sphereMesh;
                var renderer = ornament.AddComponent<MeshRenderer>();
                renderer.sharedMaterial = CreateMaterial(ornamentColors[i], true);
            }
        }

        var starObject = new GameObject("Star");
        starObject.transform.SetParent(tree.transform, false);
        starObject.transform.localPosition = new Vector3(0f, 1.72f, 0f);
        var starFilter = starObject.AddComponent<MeshFilter>();
        starFilter.sharedMesh = sphereMesh;
        starObject.transform.localScale = Vector3.one * 0.17f;
        var starRenderer = starObject.AddComponent<MeshRenderer>();
        starRenderer.sharedMaterial = CreateMaterial(Gold, true);
        starObject.AddComponent<StarBob>();

        for (int i = 0; i < 2; i++)
        {
            var ray = GameObject.CreatePrimitive(PrimitiveType.Cube);
            ray.name = "Star Ray";
            ray.transform.SetParent(starObject.transform, false);
            ray.transform.localScale = new Vector3(3.2f, 0.22f, 0.22f);
            ray.transform.localRotation = Quaternion.Euler(0f, 0f, i == 0 ? 0f : 90f);
            SetColor(ray, Gold, true);
            Destroy(ray.GetComponent<Collider>());
        }
    }

    private void BuildGifts()
    {
        var giftColors = new[] { Red, Blue, Pink, Gold, Purple, Green };
        var ribbonMesh = CreateMaterial(Ribbon, true);

        for (int i = 0; i < 6; i++)
        {
            float rad = GiftAngles[i] * Mathf.Deg2Rad;
            float radius = 0.62f;
            var gift = GameObject.CreatePrimitive(PrimitiveType.Cube);
            gift.name = "Gift " + (i + 1);
            gift.transform.position = new Vector3(
                Mathf.Cos(rad) * radius,
                0.11f,
                1.7f + Mathf.Sin(rad) * radius);
            gift.transform.localScale = Vector3.one * 0.20f;
            gift.transform.rotation = Quaternion.Euler(0f, -GiftAngles[i], 0f);
            SetColor(gift, giftColors[i]);

            var component = gift.AddComponent<Gift>();
            component.Initialize(Wishes[i % Wishes.Length], giftColors[i]);

            var ribbonA = GameObject.CreatePrimitive(PrimitiveType.Cube);
            ribbonA.name = "Ribbon A";
            ribbonA.transform.SetParent(gift.transform, false);
            ribbonA.transform.localScale = new Vector3(1.02f, 0.18f, 0.20f);
            ribbonA.GetComponent<MeshRenderer>().sharedMaterial = ribbonMesh;
            Destroy(ribbonA.GetComponent<Collider>());

            var ribbonB = GameObject.CreatePrimitive(PrimitiveType.Cube);
            ribbonB.name = "Ribbon B";
            ribbonB.transform.SetParent(gift.transform, false);
            ribbonB.transform.localScale = new Vector3(0.20f, 0.18f, 1.02f);
            ribbonB.GetComponent<MeshRenderer>().sharedMaterial = ribbonMesh;
            Destroy(ribbonB.GetComponent<Collider>());
        }
    }

    private void BuildSnow()
    {
        var snowObject = new GameObject("Snow");
        snowObject.transform.position = new Vector3(0f, 1.4f, 1.7f);
        var particles = snowObject.AddComponent<ParticleSystem>();

        var main = particles.main;
        main.startLifetime = 9f;
        main.startSpeed = 0.12f;
        main.startSize = 0.022f;
        main.maxParticles = 600;
        main.simulationSpace = ParticleSystemSimulationSpace.World;

        var emission = particles.emission;
        emission.rateOverTime = 55f;

        var shape = particles.shape;
        shape.shapeType = ParticleSystemShapeType.Box;
        shape.scale = new Vector3(3.4f, 0.2f, 3.4f);

        var velocity = particles.velocityOverLifetime;
        velocity.enabled = true;
        velocity.x = new ParticleSystem.MinMaxCurve(-0.05f, 0.05f);
        velocity.y = new ParticleSystem.MinMaxCurve(-0.16f, -0.10f);
        velocity.z = new ParticleSystem.MinMaxCurve(-0.05f, 0.05f);

        var renderer = snowObject.GetComponent<ParticleSystemRenderer>();
        var shader = Shader.Find("Particles/Standard Unlit");
        if (shader == null) shader = Shader.Find("Sprites/Default");
        if (shader == null) shader = DefaultShader;
        var material = new Material(shader);
        material.color = Color.white;
        renderer.sharedMaterial = material;
    }

    private void BuildHud()
    {
        var canvas = CreateCanvas("HUD", new Vector2(1000f, 340f), new Vector3(0f, 1.02f, 1.28f), Quaternion.Euler(0f, 180f, 0f));
        AddPanel(canvas.transform, new Vector2(1000f, 340f), new Vector2(0f, 0f), new Color(0.04f, 0.09f, 0.14f, 0.88f));

        CreateText(canvas.transform, "圣诞雪屋  Christmas Snow House", 46, FontStyle.Bold,
            new Vector2(960f, 70f), new Vector2(0f, 108f), Color.white);
        var counter = CreateText(canvas.transform, "已拆礼物 Gifts  0 / 6", 34, FontStyle.Normal,
            new Vector2(960f, 56f), new Vector2(0f, 40f), new Color(1f, 0.78f, 0.24f));
        var message = CreateText(canvas.transform, "用视线注视礼物盒约 1 秒即可拆开 / Gaze at a gift for 1s",
            30, FontStyle.Normal, new Vector2(940f, 90f), new Vector2(0f, -60f), new Color(0.78f, 0.85f, 0.94f));

        Hud = gameObject.AddComponent<HudController>();
        Hud.Initialize(counter, message, 6);
    }

    private void BuildSidePanels()
    {
        var guideCanvas = CreateCanvas("Guide Panel", new Vector2(620f, 760f),
            new Vector3(-0.92f, 1.32f, 1.42f), Quaternion.Euler(0f, 152f, 0f));
        AddPanel(guideCanvas.transform, new Vector2(620f, 760f), Vector2.zero, new Color(0.05f, 0.11f, 0.17f, 0.9f));
        CreateText(guideCanvas.transform, "玩法说明  How to Play", 40, FontStyle.Bold,
            new Vector2(560f, 60f), new Vector2(0f, 320f), Color.white);
        CreateText(guideCanvas.transform,
            "1  抬头看雪，星星会轻轻浮动\n" +
            "2  视线注视礼物盒约 1 秒拆开\n" +
            "3  每份礼物都会给你一句祝福\n" +
            "4  左右两块面板是独立窗口\n\n" +
            "1  Snow keeps falling\n" +
            "2  Gaze at a gift ~1s to open\n" +
            "3  Every gift carries a wish\n" +
            "4  Two floating panels around you",
            30, FontStyle.Normal, new Vector2(540f, 600f), new Vector2(0f, -20f), new Color(0.80f, 0.87f, 0.95f));

        var wishCanvas = CreateCanvas("Wish Panel", new Vector2(620f, 760f),
            new Vector3(0.92f, 1.32f, 1.42f), Quaternion.Euler(0f, 208f, 0f));
        AddPanel(wishCanvas.transform, new Vector2(620f, 760f), Vector2.zero, new Color(0.05f, 0.11f, 0.17f, 0.9f));
        CreateText(wishCanvas.transform, "我的心愿单  My Wishes", 40, FontStyle.Bold,
            new Vector2(560f, 60f), new Vector2(0f, 320f), Color.white);
        var wishText = CreateText(wishCanvas.transform, "还没有拆开礼物。\nNo gifts opened yet.",
            30, FontStyle.Normal, new Vector2(540f, 560f), new Vector2(0f, 0f), new Color(0.80f, 0.87f, 0.95f));
        wishText.alignment = TextAnchor.UpperLeft;

        Hud.AttachWishList(wishText);
    }

    private Canvas CreateCanvas(string name, Vector2 size, Vector3 position, Quaternion rotation)
    {
        var canvasObject = new GameObject(name);
        canvasObject.transform.position = position;
        canvasObject.transform.rotation = rotation;
        // The canvas is yawed 180 degrees to face the viewer, which mirrors its text;
        // flipping the X scale keeps the wording readable from the headset position.
        canvasObject.transform.localScale = new Vector3(-0.001f, 0.001f, 0.001f);

        var canvas = canvasObject.AddComponent<Canvas>();
        canvas.renderMode = RenderMode.WorldSpace;
        var rect = canvas.GetComponent<RectTransform>();
        rect.sizeDelta = size;

        canvasObject.AddComponent<CanvasScaler>();
        canvasObject.AddComponent<GraphicRaycaster>();
        return canvas;
    }

    private void AddPanel(Transform parent, Vector2 size, Vector2 position, Color color)
    {
        var panelObject = new GameObject("Panel Background");
        panelObject.transform.SetParent(parent, false);
        var rect = panelObject.AddComponent<RectTransform>();
        rect.sizeDelta = size;
        rect.anchoredPosition = position;
        var image = panelObject.AddComponent<Image>();
        image.color = color;
        image.raycastTarget = false;
    }

    private Text CreateText(Transform parent, string content, int fontSize, FontStyle style,
        Vector2 size, Vector2 position, Color color)
    {
        var textObject = new GameObject("Text");
        textObject.transform.SetParent(parent, false);
        var rect = textObject.AddComponent<RectTransform>();
        rect.sizeDelta = size;
        rect.anchoredPosition = position;

        var text = textObject.AddComponent<Text>();
        text.font = _font;
        text.fontSize = fontSize;
        text.fontStyle = style;
        text.text = content;
        text.color = color;
        text.alignment = TextAnchor.MiddleCenter;
        text.horizontalOverflow = HorizontalWrapMode.Wrap;
        text.verticalOverflow = VerticalWrapMode.Overflow;
        text.raycastTarget = false;
        return text;
    }

    private static Material CreateMaterial(Color color, bool unlit = false)
    {
        var shader = unlit ? Shader.Find("Unlit/Color") : null;
        if (shader == null) shader = Shader.Find("Standard");
        if (shader == null) shader = DefaultShader;
        var material = new Material(shader);
        material.color = color;
        return material;
    }

    private static Shader _defaultShader;

    /// <summary>
    /// Built-in shaders can be stripped from player builds, so fall back to the
    /// shader that ships with primitive meshes.
    /// </summary>
    private static Shader DefaultShader
    {
        get
        {
            if (_defaultShader == null)
            {
                var probe = GameObject.CreatePrimitive(PrimitiveType.Cube);
                var renderer = probe.GetComponent<MeshRenderer>();
                if (renderer != null && renderer.sharedMaterial != null)
                {
                    _defaultShader = renderer.sharedMaterial.shader;
                }
                Destroy(probe);
            }
            return _defaultShader;
        }
    }

    private static void SetColor(GameObject target, Color color, bool unlit = false)
    {
        var renderer = target.GetComponent<MeshRenderer>();
        if (renderer != null)
        {
            renderer.sharedMaterial = CreateMaterial(color, unlit);
        }
    }

    private static Mesh GetSphereMesh()
    {
        var temp = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        var mesh = temp.GetComponent<MeshFilter>().sharedMesh;
        Destroy(temp);
        return mesh;
    }

    /// <summary>Builds a simple cone mesh (radius at the base, apex on top).</summary>
    private static Mesh CreateConeMesh(float radius, float height, int segments)
    {
        var vertices = new Vector3[segments + 2];
        var normals = new Vector3[segments + 2];
        var uv = new Vector2[segments + 2];
        var triangles = new int[segments * 6];

        vertices[0] = new Vector3(0f, height * 0.5f, 0f);
        normals[0] = Vector3.up;
        uv[0] = new Vector2(0.5f, 1f);

        float halfHeight = height * 0.5f;
        for (int i = 0; i <= segments; i++)
        {
            float angle = (float)i / segments * Mathf.PI * 2f;
            float x = Mathf.Cos(angle) * radius;
            float z = Mathf.Sin(angle) * radius;
            vertices[i + 1] = new Vector3(x, -halfHeight, z);
            normals[i + 1] = new Vector3(x, radius / height, z).normalized;
            uv[i + 1] = new Vector2((float)i / segments, 0f);
        }

        int index = 0;
        for (int i = 0; i < segments; i++)
        {
            triangles[index++] = 0;
            triangles[index++] = i + 2;
            triangles[index++] = i + 1;
        }

        var mesh = new Mesh { name = "Cone" };
        mesh.vertices = vertices;
        mesh.normals = normals;
        mesh.uv = uv;
        mesh.triangles = triangles;
        mesh.RecalculateBounds();
        return mesh;
    }
}
