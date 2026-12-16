using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Desktop-only helper for the PC preview build.
/// It adds mouse look and an automatic guided tour that aims the gaze at every gift,
/// so the real dwell-to-open interaction fires without a headset.
/// </summary>
public class DesktopControls : MonoBehaviour
{
    private Camera _camera;
    private readonly List<Gift> _gifts = new List<Gift>();

    private float _yaw;
    private float _pitch;
    private Quaternion _targetRotation = Quaternion.identity;
    private bool _hasTarget;

    private int _index = -1;
    private float _hold;
    private float _introTimer = 3.5f;
    private float _elapsed;
    private bool _auto = true;
    private bool _finished;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    private static void Spawn()
    {
        var host = new GameObject("DesktopControls");
        DontDestroyOnLoad(host);
        host.AddComponent<DesktopControls>();
    }

    private void Start()
    {
        _camera = Camera.main;
        if (_camera == null)
        {
            StartCoroutine(FindCameraLater());
            return;
        }

        Setup();
    }

    private System.Collections.IEnumerator FindCameraLater()
    {
        for (int i = 0; i < 120 && _camera == null; i++)
        {
            yield return null;
            _camera = Camera.main;
        }

        if (_camera != null) Setup();
    }

    private void Setup()
    {
        // Desktop standing position, roughly eye height in front of the tree.
        _camera.transform.localPosition = new Vector3(0f, 1.50f, -0.95f);
        _yaw = _camera.transform.eulerAngles.y;
        _pitch = 0f;

        foreach (var gift in FindObjectsOfType<Gift>())
        {
            _gifts.Add(gift);
        }

        _gifts.Sort((a, b) => a.transform.position.x.CompareTo(b.transform.position.x));
        Debug.Log($"DESKTOP: {_gifts.Count} gifts registered, auto tour on");
    }

    private void Update()
    {
        if (_camera == null) return;

        _elapsed += Time.deltaTime;

        if (Input.GetKeyDown(KeyCode.F))
        {
            _auto = !_auto;
            Debug.Log("DESKTOP: auto tour " + (_auto ? "on" : "off"));
        }

        if (Input.GetKeyDown(KeyCode.R))
        {
            _index = -1;
            _finished = false;
            _introTimer = 1f;
        }

        if (_auto)
        {
            RunAutoTour();
        }
        else
        {
            ApplyMouseLook();
        }
    }

    private void RunAutoTour()
    {
        if (_finished) return;

        if (_introTimer > 0f)
        {
            _introTimer -= Time.deltaTime;
            _targetRotation = Quaternion.LookRotation(new Vector3(0f, 0.95f, 1.7f) - _camera.transform.position);
            _hasTarget = true;
            ApplySmoothLook();
            return;
        }

        if (_index < 0)
        {
            _index = 0;
            _hold = 0f;
        }

        if (_index >= _gifts.Count)
        {
            // Finish by showing the wish list panel on the right.
            _targetRotation = Quaternion.LookRotation(new Vector3(0.92f, 1.32f, 1.42f) - _camera.transform.position);
            _hasTarget = true;
            ApplySmoothLook();
            if (_elapsed > _introTimer + _gifts.Count * 2.4f + 3f)
            {
                _finished = true;
                Debug.Log("DESKTOP: tour finished");
            }

            return;
        }

        Gift gift = _gifts[_index];
        Vector3 target = gift.transform.position + Vector3.up * 0.02f;
        _targetRotation = Quaternion.LookRotation(target - _camera.transform.position);
        _hasTarget = true;
        ApplySmoothLook();

        _hold += Time.deltaTime;
        if (_hold > 2.2f)
        {
            _index++;
            _hold = 0f;
        }
    }

    private void ApplyMouseLook()
    {
        float mx = Input.GetAxisRaw("Mouse X") * 2.2f;
        float my = Input.GetAxisRaw("Mouse Y") * 1.8f;
        _yaw += mx;
        _pitch = Mathf.Clamp(_pitch - my, -80f, 80f);
        _camera.transform.localRotation = Quaternion.Euler(_pitch, _yaw, 0f);
    }

    private void ApplySmoothLook()
    {
        if (!_hasTarget) return;
        _camera.transform.rotation = Quaternion.Slerp(
            _camera.transform.rotation,
            _targetRotation,
            Mathf.Clamp(Time.deltaTime * 3.2f, 0f, 1f));
    }
}
