def test_get_rooms(client):
    response = client.get("/rooms")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 4
    
    # Assert exact shape field-for-field as required by C2
    for room in data:
        assert set(room.keys()) == {"id", "name", "capacity"}
        
    ids = [r["id"] for r in data]
    assert sorted(ids) == [3, 4, 9, 17]
