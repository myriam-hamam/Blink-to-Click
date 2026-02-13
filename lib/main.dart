import 'package:flutter/material.dart';
import 'package:flutter/foundation.dart'; // REQUIRED for WriteBuffer
import 'package:camera/camera.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:google_mlkit_face_detection/google_mlkit_face_detection.dart';

late List<CameraDescription> _cameras;

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  _cameras = await availableCameras();
  runApp(const MaterialApp(debugShowCheckedModeBanner: false, home: BlinkSystemPage()));
}

class BlinkSystemPage extends StatefulWidget {
  const BlinkSystemPage({super.key});
  @override
  State<BlinkSystemPage> createState() => _BlinkSystemPageState();
}

class _BlinkSystemPageState extends State<BlinkSystemPage> {
  CameraController? _controller;
  int _counter = 0;
  List<Face> _faces = [];
  final FlutterTts _tts = FlutterTts();
  bool _isProcessing = false;

  final FaceDetector _faceDetector = FaceDetector(
    options: FaceDetectorOptions(
      enableClassification: true,
      enableContours: true, // This enables the green dots
      performanceMode: FaceDetectorMode.accurate,
    ),
  );

  @override
  void initState() {
    super.initState();
    _initTts();
    _initCamera();
  }

  void _initTts() async {
    await _tts.setLanguage("en-US");
    await _tts.setVolume(1.0);
  }

  void _initCamera() {
    if (_cameras.length > 1) {
      _controller = CameraController(
        _cameras[1],
        ResolutionPreset.medium,
        enableAudio: false,
        imageFormatGroup: ImageFormatGroup.yuv420, // Critical for Android
      );
      _controller!.initialize().then((_) {
        if (!mounted) return;
        _controller!.startImageStream(_processImage);
        setState(() {});
      });
    }
  }

  void _onAction() {
    setState(() { _counter++; });
    _tts.speak("Blink detected");
  }

  void _processImage(CameraImage image) async {
    if (_isProcessing) return;
    _isProcessing = true;

    try {
      final inputImage = _prepareInputImage(image);
      final faces = await _faceDetector.processImage(inputImage);

      // Updating the faces list to redraw the Green Dots
      setState(() {
        _faces = faces;
      });

      for (Face face in faces) {
        double? left = face.leftEyeOpenProbability;
        double? right = face.rightEyeOpenProbability;

        if (left != null && right != null && left < 0.25 && right < 0.25) {
          _onAction();
          await Future.delayed(const Duration(milliseconds: 1500));
        }
      }
    } catch (e) {
      debugPrint("Vision error: $e");
    }
    _isProcessing = false;
  }

  InputImage _prepareInputImage(CameraImage image) {
    // This part fixes the 'Getting Image failed' error in your console
    final WriteBuffer allBytes = WriteBuffer();
    for (final Plane plane in image.planes) {
      allBytes.putUint8List(plane.bytes);
    }
    final bytes = allBytes.done().buffer.asUint8List();

    final metadata = InputImageMetadata(
      size: Size(image.width.toDouble(), image.height.toDouble()),
      rotation: InputImageRotationValue.fromRawValue(270) ?? InputImageRotation.rotation0deg,
      format: InputImageFormatValue.fromRawValue(image.format.raw) ?? InputImageFormat.nv21,
      bytesPerRow: image.planes[0].bytesPerRow,
    );

    return InputImage.fromBytes(bytes: bytes, metadata: metadata);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text("Blink System")),
      body: Stack(
        children: [
          if (_controller != null && _controller!.value.isInitialized)
            CameraPreview(_controller!),
          // Drawing the Green Dots layer
          CustomPaint(
            painter: FacePainter(_faces, _controller?.value.previewSize),
          ),
          Positioned(
            top: 40, right: 20,
            child: Text("Total: $_counter", style: const TextStyle(fontSize: 40, color: Colors.white, backgroundColor: Colors.black45)),
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton(
        onPressed: _onAction,
        child: const Icon(Icons.add),
      ),
    );
  }
}

class FacePainter extends CustomPainter {
  final List<Face> faces;
  final Size? previewSize;
  FacePainter(this.faces, this.previewSize);

  @override
  void paint(Canvas canvas, Size size) {
    if (previewSize == null) return;
    final paint = Paint()..color = Colors.greenAccent..style = PaintingStyle.fill;

    for (var face in faces) {
      face.contours.forEach((type, contour) {
        if (contour != null) {
          for (var point in contour.points) {
            // Mapping camera points to screen size
            double x = point.x.toDouble() * (size.width / previewSize!.height);
            double y = point.y.toDouble() * (size.height / previewSize!.width);
            canvas.drawCircle(Offset(x, y), 1.5, paint);
          }
        }
      });
    }
  }
  @override
  bool shouldRepaint(FacePainter oldDelegate) => true;
}