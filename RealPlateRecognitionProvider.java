package com.parking.system.adapter.ai;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Primary;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.*;
import org.springframework.stereotype.Component;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestTemplate;

/**
 * Provider thật — gọi sang Python FastAPI service để nhận diện biển số.
 *
 * Cách dùng: thêm vào application.yml:
 *   plate-recognition:
 *     service-url: http://localhost:8000
 *
 * Annotated @Primary nên Spring sẽ dùng cái này thay cho MockPlateRecognitionProvider.
 */
@Slf4j
@Primary
@Component
@RequiredArgsConstructor
public class RealPlateRecognitionProvider implements PlateRecognitionProvider {

    @Value("${plate-recognition.service-url:http://localhost:8000}")
    private String serviceUrl;

    private final RestTemplate restTemplate;
    private final ObjectMapper objectMapper;

    @Override
    public PlateRecognitionResult recognize(PlateRecognitionImage image) {
        // Không có ảnh → trả fallback ngay, không cần gọi service
        if (image.getData() == null || image.getData().length == 0) {
            String plate = (image.getFallbackPlateNumber() != null
                    && !image.getFallbackPlateNumber().isBlank())
                    ? image.getFallbackPlateNumber().trim().toUpperCase()
                    : "UNKNOWN";
            return PlateRecognitionResult.builder()
                    .plateNumber(plate)
                    .confidence(0.0)
                    .provider("YOLO_EASYOCR")
                    .build();
        }

        try {
            // Build multipart request đúng format Python service nhận
            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.MULTIPART_FORM_DATA);

            MultiValueMap<String, Object> body = new LinkedMultiValueMap<>();

            // Đính kèm file ảnh
            ByteArrayResource imageResource = new ByteArrayResource(image.getData()) {
                @Override
                public String getFilename() {
                    return image.getOriginalFileName() != null
                            ? image.getOriginalFileName()
                            : "plate.jpg";
                }
            };
            body.add("plateImage", imageResource);

            // Đính kèm fallback nếu có
            if (image.getFallbackPlateNumber() != null
                    && !image.getFallbackPlateNumber().isBlank()) {
                body.add("fallbackPlateNumber", image.getFallbackPlateNumber());
            }

            HttpEntity<MultiValueMap<String, Object>> request = new HttpEntity<>(body, headers);

            // Gọi Python service
            ResponseEntity<String> response = restTemplate.exchange(
                    serviceUrl + "/recognize",
                    HttpMethod.POST,
                    request,
                    String.class
            );

            // Parse kết quả
            JsonNode json = objectMapper.readTree(response.getBody());
            String plateNumber = json.path("plateNumber").asText("UNKNOWN");
            double confidence = json.path("confidence").asDouble(0.0);
            String provider = json.path("provider").asText("YOLO_EASYOCR");

            return PlateRecognitionResult.builder()
                    .plateNumber(plateNumber)
                    .confidence(confidence)
                    .provider(provider)
                    .build();

        } catch (Exception e) {
            log.warn("Plate recognition service unavailable, using fallback. Error: {}", e.getMessage());

            // Service lỗi → fallback thay vì crash cả hệ thống
            String plate = (image.getFallbackPlateNumber() != null
                    && !image.getFallbackPlateNumber().isBlank())
                    ? image.getFallbackPlateNumber().trim().toUpperCase()
                    : "UNKNOWN";
            return PlateRecognitionResult.builder()
                    .plateNumber(plate)
                    .confidence(0.0)
                    .provider("FALLBACK")
                    .build();
        }
    }
}
