package com.hsbc.market.service;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Service
public class MlClientService {

    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;
    private final String mlApiUrl;

    public MlClientService(ObjectMapper objectMapper, @Value("${ml.api.url}") String mlApiUrl) {
        this.objectMapper = objectMapper;
        this.mlApiUrl = mlApiUrl.endsWith("/") ? mlApiUrl.substring(0, mlApiUrl.length() - 1) : mlApiUrl;
        this.httpClient = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(10))
                .build();
    }

    public double predict(Map<String, Object> features) {
        Map<String, Object> body = new HashMap<>();
        body.put("features", features);
        return extractPrices(postPredict(body)).get(0);
    }

    public List<Double> predictBatch(List<Map<String, Object>> featuresList) {
        Map<String, Object> body = new HashMap<>();
        body.put("batch", featuresList);
        return extractPrices(postPredict(body));
    }

    public boolean isHealthy() {
        try {
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create(mlApiUrl + "/health"))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();
            HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() != 200) {
                return false;
            }
            Map<String, Object> payload = objectMapper.readValue(response.body(), new TypeReference<>() {});
            return "ok".equals(payload.get("status"));
        } catch (Exception ex) {
            return false;
        }
    }

    private Map<String, Object> postPredict(Map<String, Object> body) {
        try {
            String json = objectMapper.writeValueAsString(body);
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create(mlApiUrl + "/predict"))
                    .timeout(Duration.ofSeconds(30))
                    .header("Content-Type", "application/json")
                    .header("Accept", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(json))
                    .build();
            HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() >= 400) {
                throw new IllegalStateException(
                        "ML API request failed (" + response.statusCode() + "): " + response.body());
            }
            if (response.body() == null || response.body().isBlank()) {
                throw new IllegalStateException("Empty response from ML API");
            }
            return objectMapper.readValue(response.body(), new TypeReference<>() {});
        } catch (IllegalStateException ex) {
            throw ex;
        } catch (Exception ex) {
            throw new IllegalStateException("ML API request failed: " + ex.getMessage(), ex);
        }
    }

    private List<Double> extractPrices(Map<String, Object> response) {
        Object raw = response.get("predictions");
        if (!(raw instanceof List<?> predictions) || predictions.isEmpty()) {
            throw new IllegalStateException("ML API response missing predictions: " + response);
        }
        List<Double> prices = new ArrayList<>(predictions.size());
        for (Object item : predictions) {
            if (!(item instanceof Map<?, ?> row)) {
                throw new IllegalStateException("Unexpected prediction item: " + item);
            }
            Object price = row.get("predicted_price");
            if (!(price instanceof Number number)) {
                throw new IllegalStateException("Missing predicted_price in: " + row);
            }
            prices.add(number.doubleValue());
        }
        return prices;
    }

    public static Map<String, Object> toFeatureMap(
            double squareFootage,
            double bedrooms,
            double bathrooms,
            int yearBuilt,
            double lotSize,
            double distanceToCityCenter,
            double schoolRating) {
        Map<String, Object> map = new HashMap<>();
        map.put("square_footage", squareFootage);
        map.put("bedrooms", bedrooms);
        map.put("bathrooms", bathrooms);
        map.put("year_built", yearBuilt);
        map.put("lot_size", lotSize);
        map.put("distance_to_city_center", distanceToCityCenter);
        map.put("school_rating", schoolRating);
        return map;
    }
}
